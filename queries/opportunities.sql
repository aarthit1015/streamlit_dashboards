-- queries/opportunities_corrected.sql
-- Combined opportunities dataset (crm_lead) + sale_order & invoices summary (fixed)

SELECT
  cl.id AS opportunity_id,
  cl.name AS opportunity_name,
  cl.user_id AS salesperson_id,
  CASE
    WHEN ru.login IS NOT NULL THEN ru.login
    WHEN rp.name IS NOT NULL THEN rp.name
    ELSE NULL
  END AS salesperson,
  cl.team_id,
  cl.stage_id,
  cl.type,
  cl.expected_revenue,
  cl.probability,
  cl.date_open,
  cl.date_closed,
  cl.create_date,
  cl.partner_id,
  rp.name AS partner_name,

  -- total sales orders amount linked to this opportunity (if any)
  COALESCE((
    SELECT SUM(so.amount_total)
    FROM sale_order so
    WHERE so.opportunity_id = cl.id
  ), 0.0) AS total_order_amount,

  -- count of sale orders for the opportunity
  COALESCE((
    SELECT COUNT(1)
    FROM sale_order so
    WHERE so.opportunity_id = cl.id
  ), 0) AS total_order_count,

  -- total invoiced amounts (account_move) that reference a sale order by numeric ID
  COALESCE((
    SELECT SUM(am.amount_total)
    FROM account_move am
    JOIN sale_order so 
      ON so.id = am.invoice_origin::integer
      AND am.invoice_origin ~ '^\d+$'  -- only numeric invoice_origin
    WHERE so.opportunity_id = cl.id
  ), 0.0) AS invoices_total_via_order,

  -- fallback: account_move.invoice_origin may contain order name
  COALESCE((
    SELECT SUM(am.amount_total)
    FROM account_move am
    WHERE am.invoice_origin IS NOT NULL
      AND am.invoice_origin IN (
        SELECT name FROM sale_order WHERE opportunity_id = cl.id
      )
  ), 0.0) AS invoices_total_via_origin,

  -- final invoice amount combined
  ( COALESCE((
      SELECT SUM(am.amount_total)
      FROM account_move am
      WHERE am.invoice_origin IS NOT NULL
        AND am.invoice_origin IN (
          SELECT name FROM sale_order WHERE opportunity_id = cl.id
        )
    ),0.0) 
    + 
    COALESCE((
      SELECT SUM(am.amount_total)
      FROM account_move am
      JOIN sale_order so 
        ON so.id = am.invoice_origin::integer
        AND am.invoice_origin ~ '^\d+$'
      WHERE so.opportunity_id = cl.id
    ),0.0) 
  ) AS invoice_amount_total,

  -- derive calendar fields from create_date / date_open
  COALESCE(date_trunc('month', cl.date_open), date_trunc('month', cl.create_date))::date AS month_start,
  CASE
    WHEN cl.date_open IS NOT NULL THEN CONCAT('Q', DATE_PART('quarter', cl.date_open)::int)
    WHEN cl.create_date IS NOT NULL THEN CONCAT('Q', DATE_PART('quarter', cl.create_date)::int)
    ELSE NULL
  END AS quarter

FROM crm_lead cl
LEFT JOIN res_users ru ON ru.id = cl.user_id
LEFT JOIN res_partner rp ON rp.id = ru.partner_id
WHERE cl.active IS DISTINCT FROM FALSE;
