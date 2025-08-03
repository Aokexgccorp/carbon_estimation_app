
-- SQL Schema for carbon_project and carbon_market_price
CREATE TABLE tabcarbon_project (
    id VARCHAR(36) PRIMARY KEY,
    projcect_name VARCHAR(255),
    country VARCHAR(128),
    region VARCHAR(128),
    capital VARCHAR(128),
    coordinates JSON,
    population INT,
    area_ha FLOAT,
    polygon_geometry JSON,
    agb_mg_ha FLOAT,
    co2e_mg_ha FLOAT,
    canopy_height_avg FLOAT,
    ndvi_avg FLOAT,
    deforestation_level VARCHAR(64),
    confidence_score FLOAT,
    date_created DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tabcarbon_market_price (
    id VARCHAR(36) PRIMARY KEY,
    project_id VARCHAR(36),
    price_high FLOAT,
    price_avg FLOAT,
    price_low FLOAT,
    revenue_estimate_high FLOAT,
    revenue_estimate_avg FLOAT,
    revenue_estimate_low FLOAT,
    currency VARCHAR(8),
    date_collected DATETIME
);
