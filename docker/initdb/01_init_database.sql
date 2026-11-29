SELECT 'CREATE DATABASE odoo_app'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'odoo_app')\gexec

GRANT ALL PRIVILEGES ON DATABASE odoo_app TO odoo;
