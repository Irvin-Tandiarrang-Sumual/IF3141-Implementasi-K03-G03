@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "PROJECT_DIR=%%~fI"

docker compose version >nul 2>&1
if %errorlevel%==0 (
	set "DC=docker compose"
) else (
	docker-compose --version >nul 2>&1
	if %errorlevel%==0 (
		set "DC=docker-compose"
	) else (
		echo Error: neither "docker compose" nor "docker-compose" is available.
		exit /b 1
	)
)

pushd "%PROJECT_DIR%" || exit /b 1

echo Starting Brocode Barbershop ERP stack (PostgreSQL + Odoo)...
%DC% up -d --wait db
%DC% up -d web
if %errorlevel% neq 0 (
	echo Failed to start ERP stack.
	popd
	exit /b 1
)

echo Services started successfully!
echo Odoo Web: http://localhost:8069
echo PostgreSQL Port: 5432
echo Database Name: odoo_app

popd
exit /b 0
