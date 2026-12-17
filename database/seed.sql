
USE usms_db;

-- =====================================
-- INITIAL ROLES
-- =====================================

INSERT INTO roles (role_name)
VALUES
    ('student'),
    ('sports_admin'),
    ('system_admin');

-- =====================================
-- INITIAL DEPARTMENTS
-- =====================================

INSERT INTO departments (department_name)
VALUES
    ('Computer Science and Engineering'),
    ('Information Technology'),
    ('Civil Engineering'),
    ('Mechanical Engineering'),
    ('Electrical Engineering'),
    ('Electronics and Communication Engineering');

-- =====================================
-- SAMPLE EQUIPMENT
-- =====================================

INSERT INTO equipment
    (equipment_name, category,
     total_quantity, available_quantity)
VALUES
    ('Cricket Bat', 'Cricket', 10, 10),
    ('Cricket Ball', 'Cricket', 20, 20),
    ('Football', 'Football', 8, 8),
    ('Basketball', 'Basketball', 6, 6),
    ('Badminton Racket', 'Badminton', 12, 12),
    ('Shuttlecock', 'Badminton', 30, 30),
    ('Table Tennis Racket', 'Table Tennis', 10, 10),
    ('Volleyball', 'Volleyball', 8, 8),
    ('Chess Board', 'Indoor Games', 5, 5),
    ('Carrom Board', 'Indoor Games', 4, 4);
