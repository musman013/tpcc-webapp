# TPC-C Web Application

## Overview

This is a Flask web application that displays TPC-C retail data including orders, inventory, and payment information. The application provides a dashboard and management interface for a retail database system.

## Setup

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Database Connection**
   - Copy `.env.example` to `.env`
   - Update the database connection settings in `.env`

3. **Implement Database Connector**
   - Complete the implementation in `database/your_connector.py`
   - Follow the interface defined in `database/base_connector.py`
   - Additional code modifications may be required depending on your database provider
   - You may need to adjust SQL queries, error handling, or add dependencies as needed

4. **Run the Application**
   ```bash
   python app.py
   ```

## Application Features

- **Dashboard**: Overview of key metrics and statistics
- **Orders**: Order management and transaction history
- **Inventory**: Stock levels and item management
- **Payments**: Payment processing and history

## Success Criteria

The application is working correctly when:
- The health check endpoint (`/api/health`) returns "healthy"
- The dashboard displays real data (not zeros)
- All pages load without errors
- The ACID compliance test (`/api/test/acid`) passes successfully
- No error messages appear in the browser console or terminal

## Database Interface

Implement the following methods in `database/your_connector.py`:

```python
class DatabaseConnector(BaseDatabaseConnector):
    def __init__(self):
        # Initialize connection parameters
        
    def connect(self):
        # Establish database connection
        
    def test_connection(self) -> bool:
        # Test if connection works
        
    def execute_query(self, query: str, params=None):
        # Execute SQL query with parameters
        
    def get_provider_name(self) -> str:
        # Return provider name for display
```

## Environment Variables

Configure these variables in your `.env` file:

```bash
# Database connection settings
DB_HOST=your-database-host
DB_PORT=5432
DB_NAME=your-database-name
DB_USER=your-username
DB_PASSWORD=your-password

# Application settings
FLASK_ENV=development
SECRET_KEY=your-secret-key
PORT=5000
```

## Troubleshooting

- Check that your database credentials are correct
- Verify that the database contains TPC-C data
- Ensure all required Python packages are installed
- Check the terminal output for error messages

## Testing

Use these endpoints to verify your implementation:

- **Health Check**: `GET /api/health` - Verifies database connectivity
- **ACID Test**: `GET /api/test/acid` - Tests database transaction compliance

## API Endpoints

- `GET /` - Dashboard
- `GET /orders` - Orders page
- `GET /inventory` - Inventory page
- `GET /payments` - Payments page
- `GET /api/health` - Health check
- `GET /api/test/acid` - ACID compliance test
