package com.medifind.catalog;

import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/catalog")
public class CatalogController {

    private final JdbcTemplate databaseAccess;

    // Receives the database helper used to find medicines and pharmacies.
    public CatalogController(JdbcTemplate databaseAccess) {
        this.databaseAccess = databaseAccess;
    }

    // Public search shows medicine and pharmacy details without exposing prices.
    @GetMapping("/medicines")
    public List<MedicineSearchResult> searchMedicines(@RequestParam String query) {
        String searchTerm = makeSearchTerm(query);
        if (searchTerm.isEmpty()) {
            return List.of();
        }

        String sql = """
                SELECT medicine.id AS medicine_id,
                       medicine.brand_name,
                       medicine.generic_name,
                       medicine.strength,
                       medicine.prescription_required,
                       pharmacy.id AS pharmacy_id,
                       pharmacy.name AS pharmacy_name,
                       pharmacy.address AS pharmacy_address,
                       -- Read the pharmacy's saved map point for its directions link.
                       -- ST_Y is latitude (north/south); ST_X is longitude (east/west).
                       extensions.ST_Y(pharmacy.location::extensions.geometry) AS latitude,
                       extensions.ST_X(pharmacy.location::extensions.geometry) AS longitude,
                       SUM(inventory_batch.quantity) AS available_quantity
                FROM medicine
                JOIN pharmacy_inventory
                    ON pharmacy_inventory.medicine_id = medicine.id
                JOIN pharmacy
                    ON pharmacy.id = pharmacy_inventory.pharmacy_id
                JOIN inventory_batch
                    ON inventory_batch.inventory_id = pharmacy_inventory.id
                WHERE medicine.is_active = TRUE
                  AND pharmacy_inventory.is_available = TRUE
                  AND pharmacy.verification_status = 'verified'
                  AND inventory_batch.expiry_date >= CURRENT_DATE
                  AND inventory_batch.quantity > 0
                  AND (medicine.brand_name ILIKE ? OR medicine.generic_name ILIKE ?)
                GROUP BY medicine.id, pharmacy.id
                ORDER BY medicine.brand_name, pharmacy.name
                LIMIT 50
                """;

        String searchPattern = "%" + searchTerm + "%";
        return databaseAccess.query(sql, (row, rowNumber) -> new MedicineSearchResult(
                row.getInt("medicine_id"),
                row.getString("brand_name"),
                row.getString("generic_name"),
                row.getString("strength"),
                row.getBoolean("prescription_required"),
                row.getInt("pharmacy_id"),
                row.getString("pharmacy_name"),
                row.getString("pharmacy_address"),
                row.getDouble("latitude"),
                row.getDouble("longitude"),
                row.getLong("available_quantity")
        ), searchPattern, searchPattern);
    }

    // Only pharmacies approved by the platform are shown to visitors.
    @GetMapping("/pharmacies")
    public List<PharmacySearchResult> searchPharmacies(@RequestParam String query) {
        String searchTerm = makeSearchTerm(query);
        if (searchTerm.isEmpty()) {
            return List.of();
        }

        String sql = """
                SELECT id,
                       name,
                       address,
                       is_open,
                       -- Return coordinates so a customer can navigate to the pharmacy.
                       extensions.ST_Y(location::extensions.geometry) AS latitude,
                       extensions.ST_X(location::extensions.geometry) AS longitude
                FROM pharmacy
                WHERE verification_status = 'verified'
                  AND (name ILIKE ? OR address ILIKE ?)
                ORDER BY name
                LIMIT 50
                """;

        String searchPattern = "%" + searchTerm + "%";
        return databaseAccess.query(sql, (row, rowNumber) -> new PharmacySearchResult(
                row.getInt("id"),
                row.getString("name"),
                row.getString("address"),
                row.getBoolean("is_open"),
                row.getDouble("latitude"),
                row.getDouble("longitude")
        ), searchPattern, searchPattern);
    }

    // Finds nearby approved pharmacies and widens the search when none are close.
    @GetMapping("/nearby/pharmacies")
    public List<NearbyPharmacyResult> findNearbyPharmacies(
            @RequestParam double latitude,
            @RequestParam double longitude,
            @RequestParam(defaultValue = "5000") int radiusMeters
    ) {
        checkCoordinates(latitude, longitude);
        int safeRadius = Math.max(100, Math.min(radiusMeters, 25000));

        List<NearbyPharmacyResult> nearbyPharmacies = queryNearbyPharmacies(
                latitude, longitude, safeRadius);

        if (nearbyPharmacies.isEmpty() && safeRadius < 25000) {
            return queryNearbyPharmacies(latitude, longitude, 25000);
        }

        return nearbyPharmacies;
    }

    // Runs the pharmacy search for one chosen distance around the visitor.
    private List<NearbyPharmacyResult> queryNearbyPharmacies(
            double latitude,
            double longitude,
            int radiusMeters
    ) {
        String sql = """
                WITH visitor_location AS (
                    SELECT extensions.ST_SetSRID(
                        extensions.ST_MakePoint(?, ?), 4326
                    )::extensions.geography AS point
                )
                SELECT pharmacy.id,
                       pharmacy.name,
                       pharmacy.address,
                       pharmacy.is_open,
                       -- Include the pharmacy's exact map point for its Navigate link.
                       extensions.ST_Y(pharmacy.location::extensions.geometry) AS latitude,
                       extensions.ST_X(pharmacy.location::extensions.geometry) AS longitude,
                       extensions.ST_Distance(pharmacy.location, visitor_location.point) AS distance_meters
                FROM pharmacy
                CROSS JOIN visitor_location
                WHERE pharmacy.verification_status = 'verified'
                  AND extensions.ST_DWithin(pharmacy.location, visitor_location.point, ?)
                ORDER BY distance_meters, pharmacy.name
                LIMIT 20
                """;

        return databaseAccess.query(sql, (row, rowNumber) -> new NearbyPharmacyResult(
                row.getInt("id"),
                row.getString("name"),
                row.getString("address"),
                row.getBoolean("is_open"),
                row.getDouble("latitude"),
                row.getDouble("longitude"),
                Math.round(row.getDouble("distance_meters"))
        ), longitude, latitude, radiusMeters);
    }

    // Find available medicine nearby, then expand the search if the first area is empty.
    @GetMapping("/nearby/medicines")
    public List<NearbyMedicineResult> findNearbyMedicines(
            @RequestParam double latitude,
            @RequestParam double longitude,
            @RequestParam(defaultValue = "5000") int radiusMeters
    ) {
        checkCoordinates(latitude, longitude);
        int safeRadius = Math.max(100, Math.min(radiusMeters, 25000));

        List<NearbyMedicineResult> nearbyMedicines = queryNearbyMedicines(
                latitude, longitude, safeRadius);

        if (nearbyMedicines.isEmpty() && safeRadius < 25000) {
            return queryNearbyMedicines(latitude, longitude, 25000);
        }

        return nearbyMedicines;
    }

    // Runs the medicine search for one chosen distance around the visitor.
    private List<NearbyMedicineResult> queryNearbyMedicines(
            double latitude,
            double longitude,
            int radiusMeters
    ) {
        String sql = """
                WITH visitor_location AS (
                    SELECT extensions.ST_SetSRID(
                        extensions.ST_MakePoint(?, ?), 4326
                    )::extensions.geography AS point
                ), available_stock AS (
                    SELECT inventory_id, SUM(quantity) AS available_quantity
                    FROM inventory_batch
                    WHERE expiry_date >= CURRENT_DATE AND quantity > 0
                    GROUP BY inventory_id
                )
                SELECT medicine.id AS medicine_id,
                       medicine.brand_name,
                       medicine.generic_name,
                       medicine.strength,
                       medicine.prescription_required,
                       pharmacy.id AS pharmacy_id,
                       pharmacy.name AS pharmacy_name,
                       pharmacy.address AS pharmacy_address,
                       -- Include the pharmacy's exact map point for its Navigate link.
                       extensions.ST_Y(pharmacy.location::extensions.geometry) AS latitude,
                       extensions.ST_X(pharmacy.location::extensions.geometry) AS longitude,
                       available_stock.available_quantity,
                       extensions.ST_Distance(pharmacy.location, visitor_location.point) AS distance_meters
                FROM medicine
                JOIN pharmacy_inventory
                    ON pharmacy_inventory.medicine_id = medicine.id
                JOIN pharmacy
                    ON pharmacy.id = pharmacy_inventory.pharmacy_id
                JOIN available_stock
                    ON available_stock.inventory_id = pharmacy_inventory.id
                CROSS JOIN visitor_location
                WHERE medicine.is_active = TRUE
                  AND pharmacy_inventory.is_available = TRUE
                  AND pharmacy.verification_status = 'verified'
                  AND extensions.ST_DWithin(pharmacy.location, visitor_location.point, ?)
                ORDER BY distance_meters, medicine.brand_name
                LIMIT 50
                """;

        return databaseAccess.query(sql, (row, rowNumber) -> new NearbyMedicineResult(
                row.getInt("medicine_id"),
                row.getString("brand_name"),
                row.getString("generic_name"),
                row.getString("strength"),
                row.getBoolean("prescription_required"),
                row.getInt("pharmacy_id"),
                row.getString("pharmacy_name"),
                row.getString("pharmacy_address"),
                row.getDouble("latitude"),
                row.getDouble("longitude"),
                row.getLong("available_quantity"),
                Math.round(row.getDouble("distance_meters"))
        ), longitude, latitude, radiusMeters);
    }

    // Stop invalid coordinates before they reach the PostGIS query.
    private void checkCoordinates(double latitude, double longitude) {
        if (!Double.isFinite(latitude) || latitude < -90 || latitude > 90
                || !Double.isFinite(longitude) || longitude < -180 || longitude > 180) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Enter a valid map location.");
        }
    }

    // Trim whitespace and limit the input so search requests stay reasonable.
    private String makeSearchTerm(String query) {
        if (query == null) {
            return "";
        }

        String searchTerm = query.trim();
        if (searchTerm.length() > 100) {
            return searchTerm.substring(0, 100);
        }

        return searchTerm;
    }

    // Describes the medicine, available stock, and pharmacy directions data returned by search.
    public record MedicineSearchResult(
            Integer medicineId,
            String brandName,
            String genericName,
            String strength,
            Boolean prescriptionRequired,
            Integer pharmacyId,
            String pharmacyName,
            String pharmacyAddress,
            Double latitude,
            Double longitude,
            Long availableQuantity
    ) { }

    // Describes one pharmacy and its map coordinates returned by a text search.
    public record PharmacySearchResult(
            Integer pharmacyId,
            String name,
            String address,
            Boolean open,
            Double latitude,
            Double longitude
    ) { }

    // Describes a nearby pharmacy, its map coordinates, and distance from the visitor.
    public record NearbyPharmacyResult(
            Integer pharmacyId,
            String name,
            String address,
            Boolean open,
            Double latitude,
            Double longitude,
            Long distanceMeters
    ) { }

    // Describes nearby medicine, stock, pharmacy coordinates, and distance without its price.
    public record NearbyMedicineResult(
            Integer medicineId,
            String brandName,
            String genericName,
            String strength,
            Boolean prescriptionRequired,
            Integer pharmacyId,
            String pharmacyName,
            String pharmacyAddress,
            Double latitude,
            Double longitude,
            Long availableQuantity,
            Long distanceMeters
    ) { }
}
