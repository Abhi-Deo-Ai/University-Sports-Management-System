
CREATE DATABASE IF NOT EXISTS usms_db;
USE usms_db;

-- =====================================
-- MODULE 1: USER MANAGEMENT
-- =====================================

-- Table 1: Roles
CREATE TABLE IF NOT EXISTS roles (
    role_id INT AUTO_INCREMENT PRIMARY KEY,
    role_name VARCHAR(30) NOT NULL UNIQUE
);

-- Table 2: Departments
CREATE TABLE IF NOT EXISTS departments (
    department_id INT AUTO_INCREMENT PRIMARY KEY,
    department_name VARCHAR(100) NOT NULL UNIQUE
);

-- Table 3: Users
CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role_id INT NOT NULL,
    department_id INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (role_id)
        REFERENCES roles(role_id),

    FOREIGN KEY (department_id)
        REFERENCES departments(department_id)
);

-- =====================================
-- MODULE 2: EQUIPMENT MANAGEMENT
-- =====================================

-- Table 4: Equipment
CREATE TABLE IF NOT EXISTS equipment (
    equipment_id INT AUTO_INCREMENT PRIMARY KEY,
    equipment_name VARCHAR(100) NOT NULL UNIQUE,
    category VARCHAR(50) NOT NULL,
    total_quantity INT NOT NULL,
    available_quantity INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CHECK (total_quantity >= 0),
    CHECK (available_quantity >= 0),
    CHECK (available_quantity <= total_quantity)
);

-- Table 5: Borrowings
CREATE TABLE IF NOT EXISTS borrowings (
    borrowing_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    equipment_id INT NOT NULL,
    borrowed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    due_at DATETIME NOT NULL,
    returned_at DATETIME DEFAULT NULL,

    status ENUM('issued', 'returned')
        NOT NULL DEFAULT 'issued',

    FOREIGN KEY (user_id)
        REFERENCES users(user_id),

    FOREIGN KEY (equipment_id)
        REFERENCES equipment(equipment_id),

    INDEX idx_user_status (user_id, status),
    INDEX idx_equipment_status (equipment_id, status)
);

-- Table 6: Waiting List
CREATE TABLE IF NOT EXISTS waiting_list (
    waiting_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    equipment_id INT NOT NULL,
    requested_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    status ENUM('waiting', 'fulfilled', 'cancelled')
        NOT NULL DEFAULT 'waiting',

    FOREIGN KEY (user_id)
        REFERENCES users(user_id),

    FOREIGN KEY (equipment_id)
        REFERENCES equipment(equipment_id),

    INDEX idx_waiting_queue
        (equipment_id, status, requested_at, waiting_id)
);

USE usms_db;

-- =====================================
-- MODULE 3: FINANCIAL MANAGEMENT
-- =====================================

-- Table 7: Fines
CREATE TABLE IF NOT EXISTS fines (
    fine_id INT AUTO_INCREMENT PRIMARY KEY,
    borrowing_id INT NOT NULL UNIQUE,
    overdue_days INT NOT NULL,
    fine_amount DECIMAL(10,2) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (borrowing_id)
        REFERENCES borrowings(borrowing_id),

    CHECK (overdue_days > 0),
    CHECK (fine_amount > 0)
);

-- Table 8: Payments
CREATE TABLE IF NOT EXISTS payments (
    payment_id INT AUTO_INCREMENT PRIMARY KEY,
    fine_id INT NOT NULL,
    recorded_by INT NOT NULL,
    amount DECIMAL(10,2) NOT NULL,

    payment_method ENUM('cash', 'upi', 'card')
        NOT NULL,

    paid_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (fine_id)
        REFERENCES fines(fine_id),

    FOREIGN KEY (recorded_by)
        REFERENCES users(user_id),

    CHECK (amount > 0)
);

USE usms_db;

-- =====================================
-- MODULE 4: SPORTS ACTIVITIES
-- =====================================

-- Table 9: Notices
CREATE TABLE IF NOT EXISTS notices (
    notice_id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    content TEXT NOT NULL,
    created_by INT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (created_by)
        REFERENCES users(user_id)
);

-- Table 10: Events
CREATE TABLE IF NOT EXISTS events (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    event_name VARCHAR(150) NOT NULL,
    description TEXT,
    event_date DATETIME NOT NULL,
    venue VARCHAR(150) NOT NULL,
    max_participants INT NOT NULL,
    created_by INT NOT NULL,

    status ENUM('upcoming', 'completed', 'cancelled')
        NOT NULL DEFAULT 'upcoming',

    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (created_by)
        REFERENCES users(user_id),

    CHECK (max_participants > 0)
);

-- Table 11: Event Registrations
CREATE TABLE IF NOT EXISTS event_registrations (
    registration_id INT AUTO_INCREMENT PRIMARY KEY,
    event_id INT NOT NULL,
    user_id INT NOT NULL,
    registered_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    status ENUM('registered', 'cancelled')
        NOT NULL DEFAULT 'registered',

    FOREIGN KEY (event_id)
        REFERENCES events(event_id),

    FOREIGN KEY (user_id)
        REFERENCES users(user_id),

    UNIQUE (event_id, user_id)
);