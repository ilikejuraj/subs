-- Active spend: 12.90/month + 120.00/year + 10.00 every 2 weeks = 44.57 monthly, 534.80 yearly.
INSERT INTO subscriptions
    (service, category, active, start_date, end_date, billing_period, billing_interval, billing_date_offset, payment_method, cost, url)
VALUES
    ('Netflix', 'Entertainment', true, '2026-01-31', NULL, 'month', 1, 0, 'mBank MasterCard', 12.90, 'https://example.com/netflix'),
    ('Cloud Storage', 'Essential', true, '2025-03-15', NULL, 'year', 1, 3, 'mBank VISA', 120.00, NULL),
    ('Course Platform', 'Professional', true, '2026-01-05', NULL, 'week', 2, 0, 'mBank MasterCard', 10.00, NULL),
    ('Print Magazine', 'Entertainment', false, '2025-06-01', CURRENT_DATE + 20, 'month', 1, 0, 'mBank VISA', 7.50, 'https://www.economist.com/print');
