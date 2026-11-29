-- V5 lets each customer keep one active cart for each pharmacy.
-- One pharmacy fulfils an order, so a customer's items stay grouped by pharmacy.
-- The WHERE condition allows old, closed carts to remain as history.
CREATE UNIQUE INDEX IF NOT EXISTS one_active_cart_per_customer_pharmacy_index
    ON cart (customer_id, pharmacy_id)
    WHERE cart_status = 'active';
