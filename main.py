# Author: Nguyen Gia Phuc - 524K0011
from fastapi import FastAPI
from dal.db import init_db
from controllers import admin_controller, customer_controller, kitchen_shipper_controller

app = FastAPI(title="SaigonBite OFDH API - Team F5")

# Tu dong khoi tao 7 bang SQLite khi bat server
init_db()

# Gan 3 cum Controller (6 Use Cases)
app.include_router(admin_controller.router)
app.include_router(customer_controller.router)
app.include_router(kitchen_shipper_controller.router)