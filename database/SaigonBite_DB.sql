-- Author: Nguyen Gia Phuc - 524K0011
CREATE TABLE IF NOT EXISTS Customer (
    CustomerID INTEGER PRIMARY KEY AUTOINCREMENT,
    FullName TEXT NOT NULL,
    CustomerType TEXT NOT NULL, -- 'Local' hoac 'Tourist'
    PhoneOrPassport TEXT UNIQUE NOT NULL,
    Email TEXT
);

CREATE TABLE IF NOT EXISTS Address (
    AddressID INTEGER PRIMARY KEY AUTOINCREMENT,
    CustomerID INTEGER,
    StreetAddress TEXT NOT NULL,
    DistanceKm REAL NOT NULL,
    FOREIGN KEY (CustomerID) REFERENCES Customer(CustomerID)
);

CREATE TABLE IF NOT EXISTS Hub (
    HubID INTEGER PRIMARY KEY AUTOINCREMENT,
    HubName TEXT NOT NULL,
    Location TEXT NOT NULL,
    CapacityThreshold INTEGER DEFAULT 2,
    ActiveOrders INTEGER DEFAULT 0,
    IsBusy INTEGER DEFAULT 0 -- 0: Ranh, 1: Busy
);

CREATE TABLE IF NOT EXISTS MenuItem (
    ItemID INTEGER PRIMARY KEY AUTOINCREMENT,
    BrandName TEXT NOT NULL,
    ItemName TEXT NOT NULL,
    Price REAL NOT NULL,
    IsAvailable INTEGER DEFAULT 1 -- 1: Con mon, 0: Het mon
);

CREATE TABLE IF NOT EXISTS Orders (
    OrderID INTEGER PRIMARY KEY AUTOINCREMENT,
    CustomerID INTEGER,
    HubID INTEGER,
    ItemID INTEGER,
    Quantity INTEGER NOT NULL,
    DeliveryAddress TEXT NOT NULL,
    ShippingFee REAL DEFAULT 15000,
    Discount REAL DEFAULT 0,
    TotalAmount REAL NOT NULL,
    PaymentMethod TEXT NOT NULL, -- 'COD' hoac 'Online'
    OrderStatus TEXT DEFAULT 'Cooking', -- Cooking, Delivering, Completed
    CreatedAt DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (CustomerID) REFERENCES Customer(CustomerID),
    FOREIGN KEY (HubID) REFERENCES Hub(HubID),
    FOREIGN KEY (ItemID) REFERENCES MenuItem(ItemID)
);

CREATE TABLE IF NOT EXISTS KitchenTicket (
    TicketID INTEGER PRIMARY KEY AUTOINCREMENT,
    OrderID INTEGER,
    HubID INTEGER,
    KitchenStatus TEXT DEFAULT 'Cooking', -- Cooking -> Ready
    UpdatedAt DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (OrderID) REFERENCES Orders(OrderID),
    FOREIGN KEY (HubID) REFERENCES Hub(HubID)
);

CREATE TABLE IF NOT EXISTS DeliveryTask (
    TaskID INTEGER PRIMARY KEY AUTOINCREMENT,
    OrderID INTEGER,
    ShipperName TEXT DEFAULT 'Shipper Nguyen Van A',
    CODAmount REAL DEFAULT 0,
    DeliveryStatus TEXT DEFAULT 'Assigned', -- Assigned -> Delivered
    CompletedAt DATETIME,
    FOREIGN KEY (OrderID) REFERENCES Orders(OrderID)
);

-- DU LIEU MAU
INSERT OR IGNORE INTO Customer (CustomerID, FullName, CustomerType, PhoneOrPassport, Email) VALUES
(1, 'Nguyen Gia Phuc', 'Local', '0901234567', 'phuc@gmail.com'),
(2, 'John Smith', 'Tourist', 'P88997766', 'john@tourist.com');

INSERT OR IGNORE INTO Address (AddressID, CustomerID, StreetAddress, DistanceKm) VALUES
(1, 1, '123 Le Loi, Quan 1', 2.5),
(2, 2, 'Khach san Rex, Quan 1', 1.2);

INSERT OR IGNORE INTO Hub (HubID, HubName, Location, CapacityThreshold, ActiveOrders, IsBusy) VALUES
(1, 'Hub Quan 1', '45 Nguyen Hue, Q1', 2, 1, 0),
(2, 'Hub Quan 3', '100 Vo Van Tan, Q3', 5, 0, 0);

INSERT OR IGNORE INTO MenuItem (ItemID, BrandName, ItemName, Price, IsAvailable) VALUES
(1, 'Pho Saigon', 'Pho Bo Dac Biet', 65000, 1),
(2, 'Banh Mi Bite', 'Banh Mi Thit Nuong', 35000, 1);