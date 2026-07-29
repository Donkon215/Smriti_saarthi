ALTER TABLE partner_organizations
  ALTER COLUMN allowed_features
  SET DEFAULT ARRAY['tutor','retention','planner','mcq','knowledge','content'];

UPDATE partner_organizations
SET allowed_features = (
  SELECT array_agg(DISTINCT
    CASE feature
      WHEN 'tests' THEN 'mcq'
      WHEN 'graph' THEN 'knowledge'
      ELSE feature
    END
  )
  FROM unnest(allowed_features) AS feature
);

UPDATE partner_api_keys
SET scopes = (
  SELECT array_agg(DISTINCT
    CASE scope
      WHEN 'tests' THEN 'mcq'
      WHEN 'graph' THEN 'knowledge'
      ELSE scope
    END
  )
  FROM unnest(scopes) AS scope
);

ALTER TABLE partner_api_usage
  ALTER COLUMN api_key_id DROP NOT NULL;
