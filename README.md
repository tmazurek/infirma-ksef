# Infirma KSeF - Integrated Accounting Application

A comprehensive accounting application for Polish entrepreneurs, integrated with the mandatory KSeF (Krajowy System e-Faktur) system.

## 🎯 Purpose

This application automates the accounting workflow for self-employed professionals and small businesses in Poland by:

- **Seamless KSeF Integration**: Bidirectional communication with Poland's mandatory e-invoice system
- **Automated Tax Calculations**: PIT, VAT, and ZUS calculations with Polish tax law compliance
- **Invoice Management**: Automated retrieval of purchase invoices and streamlined sales invoice creation
- **Monthly Reporting**: Ready-to-use reports for government systems

## 🏗️ Architecture

- **Backend**: Python + FastAPI
- **Database**: PostgreSQL
- **Frontend**: React + TypeScript (planned)
- **Integration**: KSeF API v2.0

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 14+
- Valid KSeF account with API access

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/tmazurek/infirma-ksef.git
   cd infirma-ksef
   ```

2. **Set up virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -e ".[dev]"
   ```

4. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

5. **Set up database**
   ```bash
   alembic upgrade head
   ```

6. **Run the application**
   ```bash
   BE:python -m uvicorn infirma_ksef.main:app --reload
   FE: npm run dev
   ```

## 📋 Features

### ✅ Implemented
- [ ] Project structure and dependencies
- [ ] KSeF API authentication flow
- [ ] Basic invoice data models

### 🚧 In Progress
- [ ] Invoice querying and retrieval
- [ ] Tax calculation engine
- [ ] Interactive session management

### 📅 Planned
- [ ] Web dashboard
- [ ] Automated monthly reports
- [ ] ZUS threshold monitoring
- [ ] JPK_V7 generation

## 🔧 Development

### Code Quality

```bash
# Format code
black .
isort .

# Type checking
mypy .

# Run tests
pytest

# Run with coverage
pytest --cov=infirma_ksef
```

### Pre-commit Hooks

```bash
pre-commit install
```

## 📚 Documentation

- [Technical PRD](requirements.md) - Comprehensive technical requirements
- [KSeF API Documentation](https://github.com/CIRFMF/ksef-docs) - Official KSeF API docs
- [API Reference](docs/api.md) - Internal API documentation

## 🔐 Security

- All KSeF communication uses HTTPS with certificate validation
- Tokens are stored securely using system keychain
- RSA-OAEP encryption for sensitive data transmission
- No sensitive data in logs or error messages

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## ⚠️ Disclaimer

This application is a tool to assist with accounting and tax calculations. Users are responsible for verifying all calculations and ensuring compliance with current Polish tax law. The application does not provide legal or tax advice.

## 📞 Support

- [Issues](https://github.com/tmazurek/infirma-ksef/issues) - Bug reports and feature requests
- [Discussions](https://github.com/tmazurek/infirma-ksef/discussions) - General questions and community

---

**Status**: 🚧 Active Development  
**Version**: 0.1.0  
**Last Updated**: July 31, 2025
