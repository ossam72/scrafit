-- SQL script to add missing columns for geolocation and service zones
-- Execute this in PostgreSQL with: psql -U scrafit_user -d scrafit_db -f migration_fix.sql

-- Add geolocation fields to users_user table
ALTER TABLE users_user ADD COLUMN IF NOT EXISTS latitude DECIMAL(9,6) NULL;
ALTER TABLE users_user ADD COLUMN IF NOT EXISTS longitude DECIMAL(9,6) NULL;
ALTER TABLE users_user ADD COLUMN IF NOT EXISTS location_updated TIMESTAMP NULL;

-- Create catalogue_servicezone table
CREATE TABLE IF NOT EXISTS catalogue_servicezone (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    slug VARCHAR(220) UNIQUE NOT NULL,
    description TEXT,
    latitude DECIMAL(9,6) NOT NULL,
    longitude DECIMAL(9,6) NOT NULL,
    radius_km INTEGER DEFAULT 5,
    status VARCHAR(20) DEFAULT 'pending',
    is_active BOOLEAN DEFAULT TRUE,
    payment_allowed BOOLEAN DEFAULT TRUE,
    city VARCHAR(100) DEFAULT 'Ouagadougou',
    region VARCHAR(100),
    country VARCHAR(100) DEFAULT 'Burkina Faso',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert a default service zone for Ouagadougou
INSERT INTO catalogue_servicezone (name, slug, latitude, longitude, radius_km, status, city, country)
VALUES ('Ouagadougou Centre', 'ouagadougou-centre', 12.3714, -1.5197, 10, 'approved', 'Ouagadougou', 'Burkina Faso')
ON CONFLICT (slug) DO NOTHING;

-- Add a default brand if needed
INSERT INTO catalogue_brand (name, slug, description, tagline, background, is_featured, created_at)
VALUES ('Boutiques Officielles', 'boutiques-officielles', 'Collection de boutiques officielles partenaires', 'Qualité garantie', '#1a6b3a', TRUE, CURRENT_TIMESTAMP)
ON CONFLICT (slug) DO NOTHING;