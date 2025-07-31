# **Technical Product Requirements Document (PRD)**
## **KSeF-Integrated Accounting Application**

**Version:** 2.0
**Date:** 31.07.2025
**Authors:** Business Requirements (Gemini AI) + Technical Analysis (Augment Agent)
**Status:** Implementation Ready

---

## **Executive Summary**

This document combines business requirements with detailed technical specifications for implementing a comprehensive accounting application integrated with Poland's KSeF (Krajowy System e-Faktur) system. The application targets self-employed professionals and small businesses, automating invoice management, tax calculations, and regulatory compliance.

---

## **1. Business Context & Problem Statement**

### **1.1. Core Problem**
Poland's mandatory KSeF (Krajowy System e-Faktur) centralizes invoice flow but lacks comprehensive accounting capabilities. Entrepreneurs, especially self-employed professionals and small businesses (e.g., programmers on flat-rate taxation), need an integrated solution that not only handles KSeF but also automates key accounting processes: tax calculations (PIT, VAT) and ZUS contributions. Manual data transfer between systems is time-consuming and error-prone.

### **1.2. Solution Vision**
Create a comprehensive business management center for sole proprietorships. The application will use KSeF API as the primary data source for revenues and costs, automating invoicing processes and generating monthly accounting summaries, significantly simplifying and accelerating entrepreneur obligations.

### **1.3. Product Scope**

#### **In-Scope for v1.0:**
- Full bidirectional KSeF API integration
- Sales invoice creation and submission
- Automated purchase invoice retrieval
- Monthly tax calculations (PIT, VAT)
- Dynamic ZUS health insurance calculations based on income thresholds
- Report generation ready for government systems
- Secure authentication and token management
- Real-time invoice status tracking

#### **Out-of-Scope for v1.0:**
- Automatic submission to e-Deklaracje (Ministry of Finance) and PUE ZUS systems
- Payroll management (employment contracts, commissions)
- Support for taxation forms other than flat-rate taxation
- Banking system integration
- Multi-company support

---

## **2. Technical Architecture Overview**

### **2.1. Technology Stack Selection**

**Backend Framework:** Python + FastAPI
- **Rationale:** Excellent for rapid development, strong XML processing libraries, robust async support for API integrations
- **Key Libraries:**
  - `httpx` - Async HTTP client for KSeF API
  - `cryptography` - RSA/AES encryption handling
  - `lxml` - XML processing and validation
  - `sqlalchemy` - Database ORM
  - `pydantic` - Data validation and serialization

**Database:** PostgreSQL
- **Rationale:** ACID compliance for financial data, excellent JSON support for flexible invoice storage

**Frontend:** React + TypeScript
- **Rationale:** Modern, responsive UI with strong typing for financial calculations

**Infrastructure:**
- **Authentication:** JWT tokens with secure storage
- **Encryption:** Hardware Security Module (HSM) or system keychain
- **Deployment:** Docker containers with environment-specific configurations

### **2.2. System Architecture**

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Frontend      │    │   Backend API   │    │   KSeF API      │
│   (React)       │◄──►│   (FastAPI)     │◄──►│   (External)    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌─────────────────┐
                       │   PostgreSQL    │
                       │   Database      │
                       └─────────────────┘
```

### **2.3. User Personas**

**Primary Persona: "Jan, Flat-Rate Programmer"**
- **Profile:** Self-employed programmer (B2B), flat-rate taxation, VAT payer
- **Needs:** Maximum automation of "paperwork" to focus on work. Simple tool that tells him: "issue invoice here", "pay this much tax", "transfer this much to ZUS"
- **Pain Points:** Monthly logins to different systems, copying amounts, uncertainty about ZUS health insurance threshold calculations

---

## **3. Technical Requirements & API Integration**

### **3.1. KSeF API Integration Specifications**

#### **Authentication Flow Implementation**
Based on KSeF OpenAPI analysis, implement multi-step authentication:

1. **Challenge Generation:** `POST /api/v2/auth/challenge`
2. **Authentication Methods:**
   - XAdES Digital Signature: `POST /api/v2/auth/xades-signature`
   - KSeF Token: `POST /api/v2/auth/ksef-token`
3. **Token Management:** `POST /api/v2/auth/token/redeem` & `POST /api/v2/auth/token/refresh`

**Technical Requirements:**
- RSA-OAEP encryption for token transmission
- Secure token storage using system keychain
- Automatic token refresh mechanism
- Connection status monitoring

#### **Core API Endpoints Mapping**

| Business Function | KSeF API Endpoint | Implementation Priority |
|-------------------|-------------------|------------------------|
| Invoice Query | `POST /api/v2/invoices/query` | High |
| Invoice Download | `GET /api/v2/invoices/ksef/{ksefNumber}` | High |
| Session Management | `POST /api/v2/sessions/online` | High |
| Invoice Submission | `POST /api/v2/sessions/online/{ref}/invoices` | High |
| UPO Retrieval | `GET /api/v2/sessions/{ref}/invoices/{inv}/upo` | Medium |

#### **Epic 2: Fakturowanie Sprzedaży**
*Jako użytkownik, chcę w prosty sposób wystawiać faktury, które będą automatycznie wysyłane do KSeF.*

*   **User Story 2.1:** Chcę wypełnić prosty formularz z danymi faktury (nabywca, pozycje, kwoty), a aplikacja wygeneruje poprawny plik XML i wyśle go do KSeF.
    *   **Kryteria akceptacji:**
        *   Formularz zawiera walidację danych (np. format NIP, poprawność kwot).
        *   Aplikacja poprawnie wywołuje endpointy sesji interaktywnej (`/api/v2/sessions/online`).
        *   Po wysłaniu faktury, aplikacja pobiera i wyświetla status przetwarzania oraz numer KSeF.
        *   Użytkownik otrzymuje UPO (Urzędowe Poświadczenie Odbioru) dla wysłanej faktury.

#### **Epic 3: Zarządzanie Kosztami**
*Jako użytkownik, chcę, aby moje faktury kosztowe automatycznie pojawiały się w aplikacji, bez potrzeby ręcznego wprowadzania.*

*   **User Story 3.1:** Aplikacja powinna cyklicznie (np. raz dziennie) sprawdzać KSeF w poszukiwaniu nowych faktur, na których jestem nabywcą.
    *   **Kryteria akceptacji:**
        *   Aplikacja wykorzystuje endpoint `invoices/query` do wyszukiwania faktur zakupowych.
        *   Pobrane faktury są parsowane z formatu XML i wyświetlane w czytelnej liście kosztów.
        *   Użytkownik ma możliwość kategoryzacji kosztów (np. koszty operacyjne, zakup sprzętu).

#### **Epic 4: Miesięczne Rozliczenia Podatkowe (PIT i VAT)**
*Jako użytkownik, chcę co miesiąc widzieć gotowe wyliczenie podatku VAT i zaliczki na podatek dochodowy (PIT), abym wiedział, ile przelać do Urzędu Skarbowego.*

*   **User Story 4.1:** Aplikacja powinna prezentować pulpit (dashboard) z podsumowaniem miesiąca, pokazujący sumę przychodów i kosztów (z faktur VAT), a na tej podstawie obliczony podatek VAT należny i naliczony.
    *   **Kryteria akceptacji:**
        *   Aplikacja poprawnie sumuje kwoty netto i VAT z faktur sprzedażowych i kosztowych.
        *   Wyliczona jest kwota VAT do zapłaty lub do zwrotu.
        *   Aplikacja generuje dane potrzebne do wypełnienia części ewidencyjnej i deklaracyjnej pliku JPK_V7.

*   **User Story 4.2:** Aplikacja powinna obliczać miesięczną zaliczkę na podatek dochodowy na podstawie przychodów (zgodnie ze stawką ryczałtu).
    *   **Kryteria akceptacji:**
        *   Użytkownik może zdefiniować w ustawieniach swoją stawkę ryczałtu (np. 12%, 8.5%).
        *   Aplikacja sumuje przychody z faktur sprzedażowych i stosuje do nich odpowiednią stawkę.
        *   Wyliczona kwota zaliczki na PIT jest widoczna na pulpicie.

#### **Epic 5: Miesięczne Rozliczenia ZUS**
*Jako użytkownik na ryczałcie, chcę, aby aplikacja automatycznie obliczała moją składkę zdrowotną na podstawie przychodów, uwzględniając obowiązujące progi.*

*   **User Story 5.1:** Aplikacja powinna śledzić mój narastający roczny przychód i na tej podstawie określać podstawę wymiaru składki zdrowotnej.
    *   **Kryteria akceptacji:**
        *   Aplikacja monitoruje przychód w odniesieniu do progów: do 60 000 zł, 60 000 - 300 000 zł, powyżej 300 000 zł.
        *   Po przekroczeniu progu, aplikacja automatycznie stosuje wyższą podstawę do obliczenia składki zdrowotnej od kolejnego miesiąca.
        *   Użytkownik jest informowany o zbliżaniu się do kolejnego progu.

*   **User Story 5.2:** Aplikacja powinna wyświetlać pełną kwotę do zapłaty do ZUS (składki społeczne + składka zdrowotna).
    *   **Kryteria akceptacji:**
        *   Użytkownik może zdefiniować, jakie składki społeczne opłaca (np. tylko zdrowotne, preferencyjny ZUS, duży ZUS).
        *   Na pulpicie głównym widoczna jest jedna, łączna kwota do przelewu na indywidualny rachunek składkowy ZUS.

---

### 4. Wymagania Niefunkcjonalne

*   **Bezpieczeństwo:** Wrażliwe dane (tokeny KSeF) muszą być szyfrowane. Cała komunikacja z API musi odbywać się przez HTTPS.
*   **Niezawodność:** Aplikacja musi poprawnie obsługiwać błędy i wyjątki z API KSeF (np. błędy walidacji, niedostępność usługi) i informować o nich użytkownika w zrozumiały sposób.
*   **Użyteczność:** Interfejs musi być prosty, czysty i intuicyjny, zaprojektowany z myślą o osobach niebędących księgowymi.
*   **Zgodność:** Logika biznesowa dotycząca obliczeń podatkowych i ZUS musi być na bieżąco aktualizowana zgodnie ze zmianami w polskim prawie.

---

### 5. Ograniczenia i Założenia

*   **Ograniczenie:** Aplikacja jest w pełni zależna od dostępności i specyfikacji API KSeF. Każda zmiana w API może wymagać aktualizacji aplikacji.
*   **Ograniczenie:** Aplikacja nie ponosi odpowiedzialności za ostateczne rozliczenia użytkownika. Stanowi narzędzie wspomagające, a wprowadzone dane i wygenerowane wyniki powinny być weryfikowane. W aplikacji musi znaleźć się odpowiednia klauzula (disclaimer).
*   **Założenie:** Użytkownik posiada aktywne konto w KSeF oraz środek do autoryzacji (np. Profil Zaufany, podpis kwalifikowany).

---

### 6. Kryteria Sukcesu

*   **Miernik 1 (Adopcja):** Liczba aktywnych użytkowników miesięcznie.
*   **Miernik 2 (Automatyzacja):** 90% faktur przychodowych i kosztowych jest przetwarzanych przez aplikację bez ręcznej interwencji.
*   **Miernik 3 (Satysfakcja):** Użytkownicy w ankietach oceniają, że aplikacja oszczędza im co najmniej 2 godziny pracy miesięcznie.