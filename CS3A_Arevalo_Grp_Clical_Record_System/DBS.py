# DBS.py
import os
import mysql.connector
import sqlite3


class DatabaseSetup:
    """Database setup and initialization"""

    # MySQL Configuration
    MYSQL_CONFIG = {
        "host": "localhost",
        "user": "root",
        "password": "",
        "database": "clinic_dbs"
    }



    UPLOAD_DIR = "./uploads"

    @classmethod
    def setup_mysql_tables(cls):
        """Create MySQL tables if they don't exist"""
        try:
            conn = mysql.connector.connect(**cls.MYSQL_CONFIG)
            cursor = conn.cursor()

            # Create users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password VARCHAR(50) NOT NULL,
                    first_name VARCHAR(100),
                    middle_name VARCHAR(100),
                    last_name VARCHAR(100),
                    suffix_name VARCHAR(20),
                    age INT,
                    position VARCHAR(50) DEFAULT 'NURSE',
                    email VARCHAR(100),
                    sex VARCHAR(20),
                    birthdate DATE,
                    contact_number VARCHAR(20),
                    photo_path VARCHAR(255),
                    street VARCHAR(255),
                    barangay VARCHAR(255),
                    city VARCHAR(255),
                    province VARCHAR(255),
                    zip_code VARCHAR(10)
                )
            """)

            # Create ConsultationLog table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ConsultationLog (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    LastName VARCHAR(150),
                    FirstName VARCHAR(150),
                    MiddleName VARCHAR(150),
                    Suffix VARCHAR(50),
                    Age INT,
                    Sex VARCHAR(30),
                    ContactNumber VARCHAR(80),
                    EmergencyContact VARCHAR(80),
                    Diagnosis TEXT,
                    Prescription TEXT,
                    Nurse VARCHAR(255),
                    ConsultationDate DATE,
                    NurseRecommendation TEXT,
                    CreatedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create Student table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Student (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    LastName VARCHAR(150),
                    FirstName VARCHAR(150),
                    MiddleName VARCHAR(150),
                    Suffix VARCHAR(50),
                    Age INT,
                    Sex VARCHAR(10),
                    Birthdate DATE,
                    BloodType VARCHAR(5),
                    ContactNumber VARCHAR(20),
                    EmergencyNumber VARCHAR(20),
                    Street VARCHAR(255),
                    Barangay VARCHAR(255),
                    City VARCHAR(255),
                    Province VARCHAR(255),
                    ZipCode VARCHAR(10),
                    Program VARCHAR(50),
                    YearCreated INT
                )
            """)

            # Create Personnel table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS Personnel (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    LastName VARCHAR(150),
                    FirstName VARCHAR(150),
                    MiddleName VARCHAR(150),
                    Suffix VARCHAR(50),
                    Age INT,
                    Sex VARCHAR(10),
                    Birthdate DATE,
                    BloodType VARCHAR(5),
                    ContactNumber VARCHAR(20),
                    EmergencyNumber VARCHAR(20),
                    Street VARCHAR(255),
                    Barangay VARCHAR(255),
                    City VARCHAR(255),
                    Province VARCHAR(255),
                    ZipCode VARCHAR(10),
                    Department VARCHAR(50),
                    PersonnelType VARCHAR(50),
                    YearCreated INT
                )
            """)

            conn.commit()
            cursor.close()
            conn.close()
            print("MySQL tables setup complete")

        except mysql.connector.Error as e:
            print(f"MySQL setup error: {e}")



    @classmethod
    def initialize_all(cls):
        """Initialize all databases"""
        print("=== DATABASE INITIALIZATION ===")
        cls.setup_mysql_tables()
        print("=== DATABASE INITIALIZATION COMPLETE ===")

