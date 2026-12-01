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

echo Starting PostgreSQL database container...
%DC% up -d --wait db
if %errorlevel% neq 0 (
	echo Failed to start database container.
	popd
	exit /b 1
)

echo PostgreSQL is ready!
echo Host: localhost
echo Port: 5432
echo User: odoo
echo Database: odoo_app

popd
exit /b 0
