-- V4 adds sample data so the team can try the medicine and pharmacy searches.
-- A SQL comment starts with --. PostgreSQL ignores these comment lines.
-- Every row is fictional test data, not a real pharmacy, price, stock amount,
-- prescription rule, or medical recommendation.

-- First create the category names used by the sample medicines.
-- INSERT INTO means "add rows to this table". The column list tells PostgreSQL
-- which table columns receive the values below, in the same order.
-- The category name is unique, so ON CONFLICT skips a name already in the table.
INSERT INTO medicine_category (name, description)
VALUES
    ('Pain relief', 'Test category for sample pain-relief medicines.'),
    ('Allergy relief', 'Test category for sample allergy medicines.'),
    ('Digestive health', 'Test category for sample digestive-health products.'),
    ('Prescription medicines', 'Test category for sample prescription medicines.'),
    ('Vitamins and minerals', 'Test category for sample vitamins and minerals.')
ON CONFLICT (name) DO NOTHING;

-- Add ten sample medicines to the shared catalogue.
-- This INSERT ... SELECT first builds a list of sample values, then looks up
-- each category's numeric id before saving each medicine.
INSERT INTO medicine (
    category_id,
    brand_name,
    generic_name,
    strength,
    prescription_required,
    is_active
)
-- SELECT chooses the values to save. `id` is the category id found below;
-- the other values come from the sample list. TRUE makes each sample searchable.
SELECT medicine_category.id,
       sample_medicine.brand_name,
       sample_medicine.generic_name,
       sample_medicine.strength,
       sample_medicine.prescription_required,
       TRUE
-- VALUES is a small temporary list: each parenthesized line is one medicine.
-- `sample_medicine` is a short name used below for this temporary list.
FROM (VALUES
    ('Pain relief', 'MediFind TEST Paracetamol', 'paracetamol', '500 mg tablet', FALSE),
    ('Pain relief', 'MediFind TEST Ibuprofen', 'ibuprofen', '200 mg tablet', FALSE),
    ('Allergy relief', 'MediFind TEST Cetirizine', 'cetirizine', '10 mg tablet', FALSE),
    ('Digestive health', 'MediFind TEST Rehydration Salts', 'oral rehydration salts', '1 sachet', FALSE),
    ('Digestive health', 'MediFind TEST Omeprazole', 'omeprazole', '20 mg capsule', FALSE),
    ('Prescription medicines', 'MediFind TEST Amoxicillin', 'amoxicillin', '500 mg capsule', TRUE),
    ('Prescription medicines', 'MediFind TEST Metformin', 'metformin', '500 mg tablet', TRUE),
    ('Prescription medicines', 'MediFind TEST Salbutamol Inhaler', 'salbutamol', '100 micrograms per puff', TRUE),
    ('Vitamins and minerals', 'MediFind TEST Vitamin C', 'ascorbic acid', '500 mg tablet', FALSE),
    ('Vitamins and minerals', 'MediFind TEST Zinc', 'zinc', '20 mg tablet', FALSE)
) AS sample_medicine(category_name, brand_name, generic_name, strength, prescription_required)
-- JOIN combines a medicine in the sample list with its matching category row.
JOIN medicine_category
    ON medicine_category.name = sample_medicine.category_name
-- WHERE NOT EXISTS means "only continue if no matching medicine is saved yet".
WHERE NOT EXISTS (
    SELECT 1
    FROM medicine existing_medicine
    WHERE existing_medicine.brand_name = sample_medicine.brand_name
      AND existing_medicine.generic_name = sample_medicine.generic_name
      AND existing_medicine.strength = sample_medicine.strength
);

-- Add two fictional pharmacies in Takoradi.
-- They are marked verified and open so public search can show them during testing.
-- The license values and addresses are test labels, not real registration details.
-- The column list below maps each value in a VALUES row to its pharmacy column.
INSERT INTO pharmacy (
    name,
    license_number,
    address,
    location,
    verification_status,
    is_open
)
VALUES
    (
        'MediFind TEST Pharmacy - Takoradi Central',
        'MEDIFIND-TEST-LIC-001',
        'TEST DATA ONLY - Takoradi, Western Region',
        -- ST_MakePoint needs longitude first and latitude second.
        extensions.ST_SetSRID(extensions.ST_MakePoint(-1.73606, 4.87363), 4326)::extensions.geography,
        'verified',
        TRUE
    ),
    (
        'MediFind TEST Pharmacy - Takoradi East',
        'MEDIFIND-TEST-LIC-002',
        'TEST DATA ONLY - Takoradi, Western Region',
        -- This is a second nearby sample point, not a real pharmacy address.
        extensions.ST_SetSRID(extensions.ST_MakePoint(-1.721, 4.884), 4326)::extensions.geography,
        'verified',
        TRUE
    )
-- Skip a sample pharmacy if its test license number already exists.
ON CONFLICT (license_number) DO NOTHING;

-- A medicine is shared in the catalogue, but each pharmacy has its own price
-- and availability. This table connects a pharmacy to a medicine and its price.
-- Each VALUES row below contains a test license, test medicine name, and price.
INSERT INTO pharmacy_inventory (pharmacy_id, medicine_id, price, is_available)
-- SELECT looks up the real row ids that the inventory table needs to store.
SELECT pharmacy.id,
       medicine.id,
       test_item.test_price,
       TRUE
FROM (VALUES
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Paracetamol', 5.00),
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Ibuprofen', 10.00),
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Cetirizine', 8.00),
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Rehydration Salts', 12.00),
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Omeprazole', 15.00),
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Amoxicillin', 18.00),
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Metformin', 14.00),
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Salbutamol Inhaler', 35.00),
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Vitamin C', 11.00),
    ('MEDIFIND-TEST-LIC-001', 'MediFind TEST Zinc', 9.00),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Paracetamol', 5.50),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Ibuprofen', 10.50),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Cetirizine', 8.50),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Rehydration Salts', 12.50),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Omeprazole', 15.50),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Amoxicillin', 18.50),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Metformin', 14.50),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Salbutamol Inhaler', 36.00),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Vitamin C', 11.50),
    ('MEDIFIND-TEST-LIC-002', 'MediFind TEST Zinc', 9.50)
-- Give the temporary list a readable name and label each of its three columns.
) AS test_item(pharmacy_license, test_medicine_name, test_price)
-- Match each price row to its pharmacy using the test license number.
JOIN pharmacy
    ON pharmacy.license_number = test_item.pharmacy_license
-- Match each price row to its medicine using the test brand name.
JOIN medicine
    ON medicine.brand_name = test_item.test_medicine_name
-- Only connect the test pharmacies and medicines listed above.
WHERE pharmacy.license_number IN ('MEDIFIND-TEST-LIC-001', 'MEDIFIND-TEST-LIC-002')
  AND medicine.brand_name LIKE 'MediFind TEST %'
-- Skip a pharmacy-medicine pair if it is already in the inventory.
ON CONFLICT (pharmacy_id, medicine_id) DO NOTHING;

-- Inventory has a separate batch table because one item may have multiple
-- batches with different expiry dates. This adds one fictional batch per sample
-- inventory row, with 50 pretend units and an expiry one year from migration day.
INSERT INTO inventory_batch (inventory_id, batch_number, expiry_date, quantity)
SELECT pharmacy_inventory.id,
       'MEDIFIND-TEST-BATCH-' || pharmacy_inventory.id,
       CURRENT_DATE + 365,
       50
FROM pharmacy_inventory
JOIN pharmacy
    ON pharmacy.id = pharmacy_inventory.pharmacy_id
WHERE pharmacy.license_number IN ('MEDIFIND-TEST-LIC-001', 'MEDIFIND-TEST-LIC-002')
-- Skip a test batch if it is already stored for that inventory row.
ON CONFLICT (inventory_id, batch_number) DO NOTHING;
