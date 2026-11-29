package com.medifind.customer;

import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/customer/cart")
public class CustomerCartController {

    private final JdbcTemplate databaseAccess;
    private final CustomerAccountLookup customerAccountLookup;

    // Receives database access and the helper that identifies the signed-in customer.
    public CustomerCartController(JdbcTemplate databaseAccess,
            CustomerAccountLookup customerAccountLookup) {
        this.databaseAccess = databaseAccess;
        this.customerAccountLookup = customerAccountLookup;
    }

    // Returns the customer's saved cart without returning medicine prices.
    @GetMapping
    public List<CartItemSummary> getCart(Authentication signedInUser) {
        Integer customerId = customerAccountLookup.findCustomerId(signedInUser);
        return findCartItems(customerId);
    }

    // Adds a medicine to its pharmacy cart or increases the saved quantity.
    @PostMapping("/items")
    @Transactional
    public CartItemSummary addCartItem(@RequestBody AddCartItemRequest request,
            Authentication signedInUser) {
        if (request.medicineId() == null || request.pharmacyId() == null
                || request.quantity() == null || request.quantity() < 1) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Choose a medicine, pharmacy, and quantity of at least one.");
        }

        Integer customerId = customerAccountLookup.findCustomerId(signedInUser);
        Integer inventoryId = findAvailableInventoryId(request.medicineId(), request.pharmacyId());
        checkRequestedStock(inventoryId, request.quantity());

        Integer cartId = findOrCreateActiveCart(customerId, request.pharmacyId());
        Integer currentQuantity = findCartQuantity(cartId, inventoryId);
        int quantityToSave = request.quantity();
        if (currentQuantity != null) {
            quantityToSave += currentQuantity;
        }
        checkRequestedStock(inventoryId, quantityToSave);

        databaseAccess.update("""
                INSERT INTO cart_item (cart_id, inventory_id, quantity)
                VALUES (?, ?, ?)
                ON CONFLICT (cart_id, inventory_id)
                DO UPDATE SET quantity = EXCLUDED.quantity
                """, cartId, inventoryId, quantityToSave);

        return findCartItem(customerId, inventoryId);
    }

    // Changes a saved cart item's quantity after checking the current stock.
    @PutMapping("/items/{inventoryId}")
    @Transactional
    public CartItemSummary updateCartItem(@PathVariable Integer inventoryId,
            @RequestBody UpdateCartItemRequest request, Authentication signedInUser) {
        if (request.quantity() == null || request.quantity() < 1) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                    "Choose a quantity of at least one.");
        }

        Integer customerId = customerAccountLookup.findCustomerId(signedInUser);
        Integer cartId = findCartIdForItem(customerId, inventoryId);
        checkRequestedStock(inventoryId, request.quantity());

        databaseAccess.update("""
                UPDATE cart_item
                SET quantity = ?
                WHERE inventory_id = ? AND cart_id = ?
                """, request.quantity(), inventoryId, cartId);
        updateCartTime(cartId);

        return findCartItem(customerId, inventoryId);
    }

    // Removes an item only when it belongs to the signed-in customer's cart.
    @DeleteMapping("/items/{inventoryId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void removeCartItem(@PathVariable Integer inventoryId, Authentication signedInUser) {
        Integer customerId = customerAccountLookup.findCustomerId(signedInUser);
        databaseAccess.update("""
                DELETE FROM cart_item
                WHERE inventory_id = ?
                  AND cart_id IN (
                      SELECT id FROM cart
                      WHERE customer_id = ? AND cart_status = 'active'
                  )
                """, inventoryId, customerId);
    }

    // Finds an approved pharmacy's active inventory row for the selected medicine.
    private Integer findAvailableInventoryId(Integer medicineId, Integer pharmacyId) {
        List<Integer> inventoryIds = databaseAccess.query("""
                SELECT pharmacy_inventory.id
                FROM pharmacy_inventory
                JOIN pharmacy ON pharmacy.id = pharmacy_inventory.pharmacy_id
                JOIN medicine ON medicine.id = pharmacy_inventory.medicine_id
                WHERE medicine.id = ?
                  AND pharmacy.id = ?
                  AND medicine.is_active = TRUE
                  AND pharmacy_inventory.is_available = TRUE
                  AND pharmacy.verification_status = 'verified'
                """, (row, rowNumber) -> row.getInt("id"), medicineId, pharmacyId);

        if (inventoryIds.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND,
                    "This medicine is not available from that pharmacy.");
        }
        return inventoryIds.getFirst();
    }

    // Creates an active pharmacy cart or returns the one the customer already has.
    private Integer findOrCreateActiveCart(Integer customerId, Integer pharmacyId) {
        return databaseAccess.queryForObject("""
                INSERT INTO cart (customer_id, pharmacy_id, cart_status)
                VALUES (?, ?, 'active')
                ON CONFLICT (customer_id, pharmacy_id) WHERE cart_status = 'active'
                DO UPDATE SET updated_at = CURRENT_TIMESTAMP
                RETURNING id
                """, Integer.class, customerId, pharmacyId);
    }

    // Reads cart items and their current stock, but does not read or return prices.
    private List<CartItemSummary> findCartItems(Integer customerId) {
        return databaseAccess.query("""
                SELECT pharmacy_inventory.id AS inventory_id,
                       medicine.id AS medicine_id,
                       pharmacy.id AS pharmacy_id,
                       medicine.brand_name,
                       medicine.generic_name,
                       medicine.strength,
                       medicine.prescription_required,
                       pharmacy.name AS pharmacy_name,
                       cart_item.quantity,
                       COALESCE(stock.available_quantity, 0) AS available_quantity
                FROM cart
                JOIN cart_item ON cart_item.cart_id = cart.id
                JOIN pharmacy_inventory ON pharmacy_inventory.id = cart_item.inventory_id
                JOIN medicine ON medicine.id = pharmacy_inventory.medicine_id
                JOIN pharmacy ON pharmacy.id = cart.pharmacy_id
                LEFT JOIN LATERAL (
                    SELECT SUM(quantity) AS available_quantity
                    FROM inventory_batch
                    WHERE inventory_id = pharmacy_inventory.id
                      AND expiry_date >= CURRENT_DATE
                      AND quantity > 0
                ) stock ON TRUE
                WHERE cart.customer_id = ? AND cart.cart_status = 'active'
                ORDER BY pharmacy.name, medicine.brand_name
                """, (row, rowNumber) -> new CartItemSummary(
                row.getInt("inventory_id"),
                row.getInt("medicine_id"),
                row.getInt("pharmacy_id"),
                row.getString("brand_name"),
                row.getString("generic_name"),
                row.getString("strength"),
                row.getBoolean("prescription_required"),
                row.getString("pharmacy_name"),
                row.getInt("quantity"),
                row.getLong("available_quantity")), customerId);
    }

    // Finds one cart item to return after adding or updating it.
    private CartItemSummary findCartItem(Integer customerId, Integer inventoryId) {
        List<CartItemSummary> items = findCartItems(customerId).stream()
                .filter(item -> item.inventoryId().equals(inventoryId))
                .toList();
        if (items.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "This cart item was not found.");
        }
        return items.getFirst();
    }

    // Finds which active customer cart owns an item before changing its quantity.
    private Integer findCartIdForItem(Integer customerId, Integer inventoryId) {
        List<Integer> cartIds = databaseAccess.query("""
                SELECT cart.id
                FROM cart
                JOIN cart_item ON cart_item.cart_id = cart.id
                WHERE cart.customer_id = ?
                  AND cart.cart_status = 'active'
                  AND cart_item.inventory_id = ?
                """, (row, rowNumber) -> row.getInt("id"), customerId, inventoryId);
        if (cartIds.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "This cart item was not found.");
        }
        return cartIds.getFirst();
    }

    // Returns the saved quantity, or null when this item is not in the selected cart yet.
    private Integer findCartQuantity(Integer cartId, Integer inventoryId) {
        List<Integer> quantities = databaseAccess.query("""
                SELECT quantity FROM cart_item WHERE cart_id = ? AND inventory_id = ?
                """, (row, rowNumber) -> row.getInt("quantity"), cartId, inventoryId);
        if (quantities.isEmpty()) {
            return null;
        }
        return quantities.getFirst();
    }

    // Prevents the customer from saving a quantity greater than unexpired pharmacy stock.
    private void checkRequestedStock(Integer inventoryId, Integer requestedQuantity) {
        Integer activeListings = databaseAccess.queryForObject("""
                SELECT COUNT(*)
                FROM pharmacy_inventory
                JOIN medicine ON medicine.id = pharmacy_inventory.medicine_id
                JOIN pharmacy ON pharmacy.id = pharmacy_inventory.pharmacy_id
                WHERE pharmacy_inventory.id = ?
                  AND pharmacy_inventory.is_available = TRUE
                  AND medicine.is_active = TRUE
                  AND pharmacy.verification_status = 'verified'
                """, Integer.class, inventoryId);
        if (activeListings == null || activeListings == 0) {
            throw new ResponseStatusException(HttpStatus.CONFLICT,
                    "This medicine is no longer available from that pharmacy.");
        }

        Long availableQuantity = databaseAccess.queryForObject("""
                SELECT COALESCE(SUM(quantity), 0)
                FROM inventory_batch
                WHERE inventory_id = ? AND expiry_date >= CURRENT_DATE AND quantity > 0
                """, Long.class, inventoryId);

        if (availableQuantity == null || requestedQuantity > availableQuantity) {
            throw new ResponseStatusException(HttpStatus.CONFLICT,
                    "The requested quantity is higher than the pharmacy's available stock.");
        }
    }

    // Records when the customer last changed this pharmacy cart.
    private void updateCartTime(Integer cartId) {
        databaseAccess.update("UPDATE cart SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", cartId);
    }

    // Describes a saved cart item without its price.
    public record CartItemSummary(Integer inventoryId, Integer medicineId, Integer pharmacyId,
            String brandName, String genericName, String strength, Boolean prescriptionRequired,
            String pharmacyName, Integer quantity, Long availableQuantity) { }

    // Describes the medicine, pharmacy, and quantity the customer wants to add.
    public record AddCartItemRequest(Integer medicineId, Integer pharmacyId, Integer quantity) { }

    // Describes the new quantity sent when a customer edits a cart item.
    public record UpdateCartItemRequest(Integer quantity) { }
}
