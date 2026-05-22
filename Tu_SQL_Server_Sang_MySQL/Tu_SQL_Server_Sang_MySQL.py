# -*- coding: utf-8 -*-
import pyodbc
import mysql.connector
import logging
import time

# Kết nối SQL Server
def get_sqlserver_conn():
    try:
        conn = pyodbc.connect(
            'DRIVER={ODBC Driver 17 for SQL Server};SERVER=DESKTOP-RLO0VO2\\T90;DATABASE=Northwind;UID=sa;PWD=123'
        )
        logging.info("Connected to SQL Server (Northwind) successfully.")
        return conn
    except Exception as e:
        logging.error(f"Failed to connect to SQL Server: {str(e)}")
        raise

# Kết nối MySQL
def get_mysql_conn():
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="tu150804",
            database="northwindtargetdb",
            port=3306
        )
        logging.info("Connected to MySQL (targetdb) successfully.")
        return conn
    except Exception as e:
        logging.error(f"Failed to connect to MySQL: {str(e)}")
        raise

# Cấu hình logging
logging.basicConfig(filename='sync_log.txt', level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s')

# Hàm lấy thông tin cấu trúc bảng từ SQL Server
def get_table_schema_sqlserver(table_name):
    try:
        conn = get_sqlserver_conn()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = '{table_name}'
        """)
        columns = cursor.fetchall()
        schema = {col[0]: {'data_type': col[1], 'is_nullable': col[2]} for col in columns}
        logging.info(f"Retrieved schema for {table_name} from SQL Server: {schema}")
        return schema
    except Exception as e:
        logging.error(f"Error retrieving schema for {table_name} from SQL Server: {str(e)}")
        raise
    finally:
        conn.close()

# Hàm lấy thông tin cấu trúc bảng từ MySQL
def get_table_schema_mysql(table_name):
    try:
        conn = get_mysql_conn()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = '{table_name}' AND TABLE_SCHEMA = 'northwindtargetdb'
        """)
        columns = cursor.fetchall()
        schema = {col[0]: {'data_type': col[1], 'is_nullable': col[2]} for col in columns}
        logging.info(f"Retrieved schema for {table_name} from MySQL: {schema}")
        return schema
    except Exception as e:
        logging.error(f"Error retrieving schema for {table_name} from MySQL: {str(e)}")
        return {}
    finally:
        conn.close()

# Hàm lấy thông tin khóa ngoại từ SQL Server
def get_foreign_keys_sqlserver(table_name):
    try:
        conn = get_sqlserver_conn()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT 
                fk.name AS ForeignKeyName,
                OBJECT_NAME(fk.parent_object_id) AS TableName,
                COL_NAME(fc.parent_object_id, fc.parent_column_id) AS ColumnName,
                OBJECT_NAME(fk.referenced_object_id) AS ReferencedTable,
                COL_NAME(fc.referenced_object_id, fc.referenced_column_id) AS ReferencedColumn
            FROM sys.foreign_keys AS fk
            INNER JOIN sys.foreign_key_columns AS fc 
                ON fk.object_id = fc.constraint_object_id
            WHERE OBJECT_NAME(fk.parent_object_id) = '{table_name}'
        """)
        foreign_keys = cursor.fetchall()
        fk_info = [
            {
                'name': row[0],
                'table': row[1],
                'column': row[2],
                'referenced_table': row[3],
                'referenced_column': row[4]
            }
            for row in foreign_keys
        ]
        logging.info(f"Retrieved foreign keys for {table_name} from SQL Server: {fk_info}")
        return fk_info
    except Exception as e:
        logging.error(f"Error retrieving foreign keys for {table_name} from SQL Server: {str(e)}")
        return []
    finally:
        conn.close()

# Hàm lấy thông tin khóa ngoại từ MySQL
def get_foreign_keys_mysql(table_name):
    try:
        conn = get_mysql_conn()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT 
                CONSTRAINT_NAME AS ForeignKeyName,
                TABLE_NAME AS TableName,
                COLUMN_NAME AS ColumnName,
                REFERENCED_TABLE_NAME AS ReferencedTable,
                REFERENCED_COLUMN_NAME AS ReferencedColumn
            FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
            WHERE TABLE_NAME = '{table_name}' 
                AND TABLE_SCHEMA = 'northwindtargetdb'
                AND REFERENCED_TABLE_NAME IS NOT NULL
        """)
        foreign_keys = cursor.fetchall()
        fk_info = [
            {
                'name': row[0],
                'table': row[1],
                'column': row[2],
                'referenced_table': row[3],
                'referenced_column': row[4]
            }
            for row in foreign_keys
        ]
        logging.info(f"Retrieved foreign keys for {table_name} from MySQL: {fk_info}")
        return fk_info
    except Exception as e:
        logging.error(f"Error retrieving foreign keys for {table_name} from MySQL: {str(e)}")
        return []
    finally:
        conn.close()

# Hàm ánh xạ kiểu dữ liệu từ SQL Server sang MySQL
def map_data_type(sqlserver_type):
    type_mapping = {
        'int': 'INT',
        'nvarchar': 'VARCHAR(255)',
        'varchar': 'VARCHAR(255)',
        'datetime': 'DATETIME',
        'decimal': 'DECIMAL(10,2)',
        'bit': 'BOOLEAN'
    }
    return type_mapping.get(sqlserver_type.lower(), 'VARCHAR(255)')

# Hàm tạo bảng trong MySQL
def create_table_mysql(table_name, schema):
    try:
        conn = get_mysql_conn()
        cursor = conn.cursor()
        columns_def = []
        for col_name, col_info in schema.items():
            data_type = map_data_type(col_info['data_type'])
            nullable = 'NOT NULL' if col_info['is_nullable'] == 'NO' else 'NULL'
            columns_def.append(f"`{col_name}` {data_type} {nullable}")
        create_query = f"CREATE TABLE IF NOT EXISTS `{table_name}` ({', '.join(columns_def)})"
        cursor.execute(create_query)
        conn.commit()
        logging.info(f"Created table {table_name} in MySQL.")
    except Exception as e:
        logging.error(f"Error creating table {table_name} in MySQL: {str(e)}")
        raise
    finally:
        conn.close()

# Hàm sửa bảng trong MySQL (thêm/sửa/xóa cột)
def alter_table_mysql(table_name, sqlserver_schema, mysql_schema):
    try:
        conn = get_mysql_conn()
        cursor = conn.cursor()

        for col_name, col_info in sqlserver_schema.items():
            data_type = map_data_type(col_info['data_type'])
            nullable = 'NOT NULL' if col_info['is_nullable'] == 'NO' else 'NULL'
            if col_name not in mysql_schema:
                cursor.execute(f"ALTER TABLE `{table_name}` ADD COLUMN `{col_name}` {data_type} {nullable}")
                logging.info(f"Added column {col_name} to {table_name} in MySQL.")
            elif (mysql_schema[col_name]['data_type'].lower() != data_type.lower() or
                  mysql_schema[col_name]['is_nullable'] != col_info['is_nullable']):
                cursor.execute(f"ALTER TABLE `{table_name}` MODIFY COLUMN `{col_name}` {data_type} {nullable}")
                logging.info(f"Modified column {col_name} in {table_name} in MySQL.")

        for col_name in mysql_schema:
            if col_name not in sqlserver_schema:
                cursor.execute(f"ALTER TABLE `{table_name}` DROP COLUMN `{col_name}`")
                logging.info(f"Dropped column {col_name} from {table_name} in MySQL.")

        conn.commit()
    except Exception as e:
        logging.error(f"Error altering table {table_name} in MySQL: {str(e)}")
        raise
    finally:
        conn.close()

# Hàm xóa bảng trong MySQL
def drop_table_mysql(table_name):
    try:
        conn = get_mysql_conn()
        cursor = conn.cursor()
        cursor.execute(f"DROP TABLE IF EXISTS `{table_name}`")
        conn.commit()
        logging.info(f"Dropped table {table_name} from MySQL.")
    except Exception as e:
        logging.error(f"Error dropping table {table_name} from MySQL: {str(e)}")
        raise
    finally:
        conn.close()

# Hàm đồng bộ khóa ngoại trong MySQL
def sync_foreign_keys(table_name):
    try:
        sqlserver_fks = get_foreign_keys_sqlserver(table_name)
        mysql_fks = get_foreign_keys_mysql(table_name)
        mysql_fk_names = {fk['name'] for fk in mysql_fks}

        conn = get_mysql_conn()
        cursor = conn.cursor()

        sqlserver_fk_names = {fk['name'] for fk in sqlserver_fks}
        fks_to_delete = mysql_fk_names - sqlserver_fk_names
        for fk_name in fks_to_delete:
            cursor.execute(f"ALTER TABLE `{table_name}` DROP FOREIGN KEY `{fk_name}`")
            logging.info(f"Dropped foreign key {fk_name} from {table_name} in MySQL.")

        for fk in sqlserver_fks:
            fk_name = fk['name']
            column = fk['column']
            referenced_table = fk['referenced_table']
            referenced_column = fk['referenced_column']

            existing_fk = next((f for f in mysql_fks if f['name'] == fk_name), None)
            if existing_fk:
                if (existing_fk['column'] != column or
                        existing_fk['referenced_table'] != referenced_table or
                        existing_fk['referenced_column'] != referenced_column):
                    cursor.execute(f"ALTER TABLE `{table_name}` DROP FOREIGN KEY `{fk_name}`")
                    logging.info(f"Dropped outdated foreign key {fk_name} from {table_name} in MySQL.")
                    existing_fk = None

            if not existing_fk:
                cursor.execute(f"""
                    ALTER TABLE `{table_name}`
                    ADD CONSTRAINT `{fk_name}`
                    FOREIGN KEY (`{column}`)
                    REFERENCES `{referenced_table}` (`{referenced_column}`)
                """)
                logging.info(f"Added foreign key {fk_name} to {table_name} in MySQL: {column} -> {referenced_table}({referenced_column}).")

        conn.commit()
    except Exception as e:
        logging.error(f"Error syncing foreign keys for {table_name} in MySQL: {str(e)}")
        raise
    finally:
        conn.close()

# Đồng bộ cấu trúc bảng
def sync_table_structure(table_name):
    try:
        sqlserver_schema = get_table_schema_sqlserver(table_name)
        if not sqlserver_schema:
            logging.info(f"Table {table_name} does not exist in SQL Server. Dropping from MySQL if exists.")
            drop_table_mysql(table_name)
            return False

        mysql_schema = get_table_schema_mysql(table_name)

        if not mysql_schema:
            create_table_mysql(table_name, sqlserver_schema)
        else:
            alter_table_mysql(table_name, sqlserver_schema, mysql_schema)

        sync_foreign_keys(table_name)
        return True
    except Exception as e:
        logging.error(f"Error syncing table structure for {table_name}: {str(e)}")
        return False

# Đồng bộ Customer
def sync_customer():
    sql_conn = None
    mysql_conn = None
    try:
        if not sync_table_structure('Customer'):
            return

        sql_conn = get_sqlserver_conn()
        mysql_conn = get_mysql_conn()
        sql_cursor = sql_conn.cursor()
        mysql_cursor = mysql_conn.cursor()

        sql_cursor.execute("SELECT Id, FirstName, LastName, City, Country, Phone FROM Customer")
        sql_customers = sql_cursor.fetchall()
        logging.info(f"Found {len(sql_customers)} customers in SQL Server.")

        mysql_cursor.execute("SELECT Id FROM Customer")
        mysql_ids = {row[0] for row in mysql_cursor.fetchall()}
        logging.info(f"MySQL Customer IDs: {mysql_ids}")

        sql_ids = {customer[0] for customer in sql_customers}
        ids_to_delete = mysql_ids - sql_ids
        for customer_id in ids_to_delete:
            mysql_cursor.execute("DELETE FROM Customer WHERE Id = %s", (customer_id,))
            logging.info(f"Deleted Customer from MySQL: id={customer_id}")

        for customer in sql_customers:
            customer_id, first_name, last_name, city, country, phone = customer
            logging.info(f"Processing Customer: id={customer_id}, name={first_name} {last_name}")
            if customer_id not in mysql_ids:
                mysql_cursor.execute(
                    "INSERT INTO Customer (Id, FirstName, LastName, City, Country, Phone) VALUES (%s, %s, %s, %s, %s, %s)",
                    (customer_id, first_name, last_name, city, country, phone)
                )
                logging.info(f"Inserted Customer to MySQL: id={customer_id}")
            else:
                mysql_cursor.execute(
                    "UPDATE Customer SET FirstName=%s, LastName=%s, City=%s, Country=%s, Phone=%s WHERE Id=%s",
                    (first_name, last_name, city, country, phone, customer_id)
                )
                logging.info(f"Updated Customer in MySQL: id={customer_id}")

        mysql_conn.commit()
        logging.info("Committed Customer changes to MySQL.")
    except Exception as e:
        logging.error(f"Error in sync_customer: {str(e)}")
    finally:
        if sql_conn is not None:
            sql_conn.close()
        if mysql_conn is not None:
            mysql_conn.close()

# Đồng bộ Order
def sync_order():
    sql_conn = None
    mysql_conn = None
    try:
        if not sync_table_structure('Order'):
            return

        sql_conn = get_sqlserver_conn()
        mysql_conn = get_mysql_conn()
        sql_cursor = sql_conn.cursor()
        mysql_cursor = mysql_conn.cursor()

        sql_cursor.execute("SELECT Id, OrderDate, OrderNumber, CustomerId, TotalAmount FROM [Order]")
        sql_orders = sql_cursor.fetchall()
        logging.info(f"Found {len(sql_orders)} orders in SQL Server.")

        mysql_cursor.execute("SELECT Id FROM `Order`")
        mysql_ids = {row[0] for row in mysql_cursor.fetchall()}
        logging.info(f"MySQL Order IDs: {mysql_ids}")

        sql_ids = {order[0] for order in sql_orders}
        ids_to_delete = mysql_ids - sql_ids
        for order_id in ids_to_delete:
            mysql_cursor.execute("DELETE FROM `Order` WHERE Id = %s", (order_id,))
            logging.info(f"Deleted Order from MySQL: id={order_id}")

        for order in sql_orders:
            order_id, order_date, order_number, customer_id, total_amount = order
            logging.info(f"Processing Order: id={order_id}, customer_id={customer_id}")
            if order_id not in mysql_ids:
                mysql_cursor.execute(
                    "INSERT INTO `Order` (Id, OrderDate, OrderNumber, CustomerId, TotalAmount) VALUES (%s, %s, %s, %s, %s)",
                    (order_id, order_date, order_number, customer_id, total_amount)
                )
                logging.info(f"Inserted Order to MySQL: id={order_id}")
            else:
                mysql_cursor.execute(
                    "UPDATE `Order` SET OrderDate=%s, OrderNumber=%s, CustomerId=%s, TotalAmount=%s WHERE Id=%s",
                    (order_date, order_number, customer_id, total_amount, order_id)
                )
                logging.info(f"Updated Order in MySQL: id={order_id}")

        mysql_conn.commit()
        logging.info("Committed Order changes to MySQL.")
    except Exception as e:
        logging.error(f"Error in sync_order: {str(e)}")
    finally:
        if sql_conn is not None:
            sql_conn.close()
        if mysql_conn is not None:
            mysql_conn.close()

# Đồng bộ OrderItem
def sync_orderitem():
    sql_conn = None
    mysql_conn = None
    try:
        if not sync_table_structure('OrderItem'):
            return

        sql_conn = get_sqlserver_conn()
        mysql_conn = get_mysql_conn()
        sql_cursor = sql_conn.cursor()
        mysql_cursor = mysql_conn.cursor()

        sql_cursor.execute("SELECT Id, OrderId, ProductId, UnitPrice, Quantity FROM OrderItem")
        sql_orderitems = sql_cursor.fetchall()
        logging.info(f"Found {len(sql_orderitems)} order items in SQL Server.")

        mysql_cursor.execute("SELECT Id FROM OrderItem")
        mysql_ids = {row[0] for row in mysql_cursor.fetchall()}
        logging.info(f"MySQL OrderItem IDs: {mysql_ids}")

        sql_ids = {item[0] for item in sql_orderitems}
        ids_to_delete = mysql_ids - sql_ids
        for item_id in ids_to_delete:
            mysql_cursor.execute("DELETE FROM OrderItem WHERE Id = %s", (item_id,))
            logging.info(f"Deleted OrderItem from MySQL: id={item_id}")

        for orderitem in sql_orderitems:
            orderitem_id, order_id, product_id, unit_price, quantity = orderitem
            logging.info(f"Processing OrderItem: id={orderitem_id}, order_id={order_id}")
            if orderitem_id not in mysql_ids:
                mysql_cursor.execute(
                    "INSERT INTO OrderItem (Id, OrderId, ProductId, UnitPrice, Quantity) VALUES (%s, %s, %s, %s, %s)",
                    (orderitem_id, order_id, product_id, unit_price, quantity)
                )
                logging.info(f"Inserted OrderItem to MySQL: id={orderitem_id}")
            else:
                mysql_cursor.execute(
                    "UPDATE OrderItem SET OrderId=%s, ProductId=%s, UnitPrice=%s, Quantity=%s WHERE Id=%s",
                    (order_id, product_id, unit_price, quantity, orderitem_id)
                )
                logging.info(f"Updated OrderItem in MySQL: id={orderitem_id}")

        mysql_conn.commit()
        logging.info("Committed OrderItem changes to MySQL.")
    except Exception as e:
        logging.error(f"Error in sync_orderitem: {str(e)}")
    finally:
        if sql_conn is not None:
            sql_conn.close()
        if mysql_conn is not None:
            mysql_conn.close()

# Đồng bộ Product
def sync_product():
    sql_conn = None
    mysql_conn = None
    try:
        if not sync_table_structure('Product'):
            return

        sql_conn = get_sqlserver_conn()
        mysql_conn = get_mysql_conn()
        sql_cursor = sql_conn.cursor()
        mysql_cursor = mysql_conn.cursor()

        sql_cursor.execute("SELECT Id, ProductName, SupplierId, UnitPrice, Package, IsDiscontinued FROM Product")
        sql_products = sql_cursor.fetchall()
        logging.info(f"Found {len(sql_products)} products in SQL Server.")

        mysql_cursor.execute("SELECT Id FROM Product")
        mysql_ids = {row[0] for row in mysql_cursor.fetchall()}
        logging.info(f"MySQL Product IDs: {mysql_ids}")

        sql_ids = {product[0] for product in sql_products}
        ids_to_delete = mysql_ids - sql_ids
        for product_id in ids_to_delete:
            mysql_cursor.execute("DELETE FROM Product WHERE Id = %s", (product_id,))
            logging.info(f"Deleted Product from MySQL: id={product_id}")

        for product in sql_products:
            product_id, product_name, supplier_id, unit_price, package, is_discontinued = product
            logging.info(f"Processing Product: id={product_id}, name={product_name}")
            if product_id not in mysql_ids:
                mysql_cursor.execute(
                    "INSERT INTO Product (Id, ProductName, SupplierId, UnitPrice, Package, IsDiscontinued) VALUES (%s, %s, %s, %s, %s, %s)",
                    (product_id, product_name, supplier_id, unit_price, package, is_discontinued)
                )
                logging.info(f"Inserted Product to MySQL: id={product_id}")
            else:
                mysql_cursor.execute(
                    "UPDATE Product SET ProductName=%s, SupplierId=%s, UnitPrice=%s, Package=%s, IsDiscontinued=%s WHERE Id=%s",
                    (product_name, supplier_id, unit_price, package, is_discontinued, product_id)
                )
                logging.info(f"Updated Product in MySQL: id={product_id}")

        mysql_conn.commit()
        logging.info("Committed Product changes to MySQL.")
    except Exception as e:
        logging.error(f"Error in sync_product: {str(e)}")
    finally:
        if sql_conn is not None:
            sql_conn.close()
        if mysql_conn is not None:
            mysql_conn.close()

# Đồng bộ Supplier
def sync_supplier():
    sql_conn = None
    mysql_conn = None
    try:
        if not sync_table_structure('Supplier'):
            return

        sql_conn = get_sqlserver_conn()
        mysql_conn = get_mysql_conn()
        sql_cursor = sql_conn.cursor()
        mysql_cursor = mysql_conn.cursor()

        sql_cursor.execute("SELECT Id, CompanyName, ContactName, ContactTitle, City, Country, Phone, Fax FROM Supplier")
        sql_suppliers = sql_cursor.fetchall()
        logging.info(f"Found {len(sql_suppliers)} suppliers in SQL Server.")

        mysql_cursor.execute("SELECT Id FROM Supplier")
        mysql_ids = {row[0] for row in mysql_cursor.fetchall()}
        logging.info(f"MySQL Supplier IDs: {mysql_ids}")

        sql_ids = {supplier[0] for supplier in sql_suppliers}
        ids_to_delete = mysql_ids - sql_ids
        for supplier_id in ids_to_delete:
            mysql_cursor.execute("DELETE FROM Supplier WHERE Id = %s", (supplier_id,))
            logging.info(f"Deleted Supplier from MySQL: id={supplier_id}")

        for supplier in sql_suppliers:
            supplier_id, company_name, contact_name, contact_title, city, country, phone, fax = supplier
            logging.info(f"Processing Supplier: id={supplier_id}, name={company_name}")
            if supplier_id not in mysql_ids:
                mysql_cursor.execute(
                    "INSERT INTO Supplier (Id, CompanyName, ContactName, ContactTitle, City, Country, Phone, Fax) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                    (supplier_id, company_name, contact_name, contact_title, city, country, phone, fax)
                )
                logging.info(f"Inserted Supplier to MySQL: id={supplier_id}")
            else:
                mysql_cursor.execute(
                    "UPDATE Supplier SET CompanyName=%s, ContactName=%s, ContactTitle=%s, City=%s, Country=%s, Phone=%s, Fax=%s WHERE Id=%s",
                    (company_name, contact_name, contact_title, city, country, phone, fax, supplier_id)
                )
                logging.info(f"Updated Supplier in MySQL: id={supplier_id}")

        mysql_conn.commit()
        logging.info("Committed Supplier changes to MySQL.")
    except Exception as e:
        logging.error(f"Error in sync_supplier: {str(e)}")
    finally:
        if sql_conn is not None:
            sql_conn.close()
        if mysql_conn is not None:
            mysql_conn.close()

# Đồng bộ TestTable
def sync_testtable():
    sql_conn = None
    mysql_conn = None
    try:
        if not sync_table_structure('TestTable'):
            return

        sql_conn = get_sqlserver_conn()
        mysql_conn = get_mysql_conn()
        sql_cursor = sql_conn.cursor()
        mysql_cursor = mysql_conn.cursor()

        sql_cursor.execute("SELECT Id, Name, CreatedDate FROM TestTable")
        sql_records = sql_cursor.fetchall()
        logging.info(f"Found {len(sql_records)} records in TestTable in SQL Server.")

        mysql_cursor.execute("SELECT Id FROM TestTable")
        mysql_ids = {row[0] for row in mysql_cursor.fetchall()}
        logging.info(f"MySQL TestTable IDs: {mysql_ids}")

        sql_ids = {record[0] for record in sql_records}
        ids_to_delete = mysql_ids - sql_ids
        for record_id in ids_to_delete:
            mysql_cursor.execute("DELETE FROM TestTable WHERE Id = %s", (record_id,))
            logging.info(f"Deleted TestTable record from MySQL: id={record_id}")

        for record in sql_records:
            record_id, name, created_date = record
            logging.info(f"Processing TestTable record: id={record_id}, name={name}")
            if record_id not in mysql_ids:
                mysql_cursor.execute(
                    "INSERT INTO TestTable (Id, Name, CreatedDate) VALUES (%s, %s, %s)",
                    (record_id, name, created_date)
                )
                logging.info(f"Inserted TestTable record to MySQL: id={record_id}")
            else:
                mysql_cursor.execute(
                    "UPDATE TestTable SET Name=%s, CreatedDate=%s WHERE Id=%s",
                    (name, created_date, record_id)
                )
                logging.info(f"Updated TestTable record in MySQL: id={record_id}")

        mysql_conn.commit()
        logging.info("Committed TestTable changes to MySQL.")
    except Exception as e:
        logging.error(f"Error in sync_testtable: {str(e)}")
    finally:
        if sql_conn is not None:
            sql_conn.close()
        if mysql_conn is not None:
            mysql_conn.close()

# Đồng bộ CustomerAddress
def sync_customeraddress():
    sql_conn = None
    mysql_conn = None
    try:
        if not sync_table_structure('CustomerAddress'):
            return

        sql_conn = get_sqlserver_conn()
        mysql_conn = get_mysql_conn()
        sql_cursor = sql_conn.cursor()
        mysql_cursor = mysql_conn.cursor()

        sql_cursor.execute("SELECT AddressId, CustomerId, StreetAddress, City, State, PostalCode, Country, IsPrimary, CreatedDate FROM CustomerAddress")
        sql_records = sql_cursor.fetchall()
        logging.info(f"Found {len(sql_records)} records in CustomerAddress in SQL Server.")

        mysql_cursor.execute("SELECT AddressId FROM CustomerAddress")
        mysql_ids = {row[0] for row in mysql_cursor.fetchall()}
        logging.info(f"MySQL CustomerAddress IDs: {mysql_ids}")

        sql_ids = {record[0] for record in sql_records}
        ids_to_delete = mysql_ids - sql_ids
        for address_id in ids_to_delete:
            mysql_cursor.execute("DELETE FROM CustomerAddress WHERE AddressId = %s", (address_id,))
            logging.info(f"Deleted CustomerAddress record from MySQL: id={address_id}")

        for record in sql_records:
            address_id, customer_id, street_address, city, state, postal_code, country, is_primary, created_date = record
            logging.info(f"Processing CustomerAddress record: id={address_id}, customer_id={customer_id}")
            if address_id not in mysql_ids:
                mysql_cursor.execute(
                    "INSERT INTO CustomerAddress (AddressId, CustomerId, StreetAddress, City, State, PostalCode, Country, IsPrimary, CreatedDate) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (address_id, customer_id, street_address, city, state, postal_code, country, is_primary, created_date)
                )
                logging.info(f"Inserted CustomerAddress record to MySQL: id={address_id}")
            else:
                mysql_cursor.execute(
                    "UPDATE CustomerAddress SET CustomerId=%s, StreetAddress=%s, City=%s, State=%s, PostalCode=%s, Country=%s, IsPrimary=%s, CreatedDate=%s WHERE AddressId=%s",
                    (customer_id, street_address, city, state, postal_code, country, is_primary, created_date, address_id)
                )
                logging.info(f"Updated CustomerAddress record in MySQL: id={address_id}")

        mysql_conn.commit()
        logging.info("Committed CustomerAddress changes to MySQL.")
    except Exception as e:
        logging.error(f"Error in sync_customeraddress: {str(e)}")
    finally:
        if sql_conn is not None:
            sql_conn.close()
        if mysql_conn is not None:
            mysql_conn.close()

# Hàm đồng bộ tất cả bảng
def sync_all():
    logging.info("Starting immediate synchronization...")
    sync_customer()
    sync_order()
    sync_orderitem()
    sync_product()
    sync_supplier()
    sync_testtable()
    sync_customeraddress()
    logging.info("Finished immediate synchronization.")

if __name__ == "__main__":
    logging.info("Starting synchronization service...")
    while True:
        user_input = input("Enter 'sync' to synchronize immediately, 'exit' to quit: ")
        if user_input.lower() == 'sync':
            sync_all()
        elif user_input.lower() == 'exit':
            logging.info("Exiting synchronization service...")
            break
        time.sleep(1)