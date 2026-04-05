# Setup and Development Guide

## Prerequisites

- Python 3.8 or higher
- pip (Python package installer)
- Git
- Virtual environment (recommended)

## Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd AI_finance_zip
```

### 2. Create Virtual Environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Initialize Database

The database will be automatically created when you run the application for the first time. The `init_db()` function in `app.py` handles this.

## Running the Application

### Development Mode

```bash
python app.py
```

The application will start on `http://localhost:5000`

### Production Deployment

For production deployment, consider using:

- **Gunicorn**: `gunicorn -w 4 -b 0.0.0.0:8000 app:app`
- **Docker**: Create a Dockerfile for containerized deployment
- **Heroku/AWS/Google Cloud**: Cloud platform deployment

## Configuration

### Environment Variables

Create a `.env` file in the root directory:

```env
GROQ_API_KEY=your_groq_api_key_here
FLASK_ENV=development
SECRET_KEY=your_secret_key_here
DATABASE_URL=sqlite:///finance.db
```

### API Keys

- **Groq API Key**: Obtain from [Groq Console](https://console.groq.com/)
- Currently hardcoded in `ai_service.py` and `agent.py` - move to environment variables for security

## Development Workflow

### Code Structure

- `app.py`: Entry point, Flask app initialization
- `routes/`: URL routing and request handling
- `services/`: Business logic and external integrations
- `database/`: Data models and database operations
- `templates/`: HTML templates
- `static/`: CSS, JavaScript, images

### Adding New Features

1. **Routes**: Add new endpoints in `routes/main_routes.py`
2. **Services**: Implement business logic in appropriate service files
3. **Templates**: Create HTML templates in `templates/`
4. **Database**: Update models in `database/models.py`

### Testing

Currently no automated tests are implemented. Consider adding:

- Unit tests for services
- Integration tests for routes
- End-to-end tests with Selenium

### Code Quality

- Use type hints where possible
- Follow PEP 8 style guidelines
- Add docstrings to functions
- Use meaningful variable names

## Database Management

### SQLite Database

The application uses SQLite (`finance.db`) for data storage.

### Database Operations

- **Initialization**: Automatic on first run
- **Migrations**: Manual schema updates required
- **Backup**: Copy `finance.db` file

### Sample Data

Sample data is loaded from `data/sample_data.csv` on startup.

## API Usage

### Groq API

- Model: `llama-3.1-8b-instant`
- Used for: Chat completions, financial advice generation
- Rate limits: Check Groq documentation

### LangChain Integration

- Tools: Custom financial tools for data retrieval
- Memory: Conversation buffer for chat persistence
- Chains: Prompt engineering for consistent responses

## Troubleshooting

### Common Issues

1. **Import Errors**: Ensure all dependencies are installed
2. **Database Errors**: Delete `finance.db` and restart to recreate
3. **AI Service Unavailable**: Check Groq API key and internet connection
4. **Port Already in Use**: Change port in `app.py` or kill process using port 5000

### Debug Mode

Enable debug mode in `app.py`:

```python
if __name__ == "__main__":
    app.run(debug=True)
```

### Logging

Add logging to troubleshoot issues:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Deployment Checklist

- [ ] Move API keys to environment variables
- [ ] Set `FLASK_ENV=production`
- [ ] Configure proper secret key
- [ ] Set up database backups
- [ ] Enable HTTPS
- [ ] Configure firewall
- [ ] Set up monitoring
- [ ] Test all features

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes
4. Test thoroughly
5. Submit a pull request

## Support

For issues and questions:
- Check the troubleshooting section
- Review the technical documentation
- Open an issue on GitHub</content>
<parameter name="filePath">E:\AI_finance_adv_1\AI_finance_adv\AI_finance_zip\SETUP.md