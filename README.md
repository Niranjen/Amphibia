# Amphibia

Amphibia is a community-driven, evidence-based online encyclopedia dedicated to documenting frog species, scientific classifications, habitats, behaviours, conservation and other biological characteristics.

Inspired by collaborative platforms such as Wikipedia, Amphibia allows registered contributors to create species articles, publish scientific information and provide supporting references without requiring prior administrative approval.

The platform distinguishes between information submitted by contributors and information independently assessed by authorised reviewers. Verification applies to individual scientific revisions rather than entire articles, supporting transparency, accountability and responsible scientific communication.

## Screenshots

<img width="1512" height="823" alt="Amphibia encyclopedia homepage" src="https://github.com/user-attachments/assets/d8297e8d-9734-436c-9ebc-28dbf1f6851d" />

## Overview

Amphibia aims to make scientific knowledge about frogs accessible, transparent and collaboratively maintained.

Registered users can create new species articles and contribute scientific information to existing articles. Every new species article must include an initial scientific contribution supported by at least one reference.

Contributions are published following successful input validation without requiring prior scientific approval. Newly published information receives a **Not reviewed** status and may subsequently be assessed by an authorised reviewer.

The platform maintains individual revision histories, records contributor identities and preserves previous scientific reviews. Modifying a verified contribution creates a new revision without transferring its earlier verification status.

## Features

### Species Encyclopedia

- Community-created frog species articles.
- Public article access without account registration.
- Common and scientific species names.
- Structured taxonomic classification.
- Automatic generation of species article URLs.
- Case-insensitive duplicate scientific name prevention.
- Search by common name, scientific name, genus or family.
- Categorised scientific contributions.
- Species creator attribution for newly published articles.
- Paginated species directory and scientific contributions.

### Community Contributions

- User registration and authentication.
- Species article creation without administrator approval.
- Scientific contribution publication.
- Mandatory supporting references.
- Support for additional references.
- Duplicate reference removal.
- Contribution editing and revision management.
- Individual revision authorship.
- Public contributor attribution.
- Automatic validation of submitted species information.
- Protection against conflicting or outdated editing submissions.

The collaborative editing architecture supports contributions from multiple authors. Editing another contributor's existing work is controlled through an application setting and remains disabled by default pending final integration and moderation checks.

### Scientific Categories

Scientific contributions can be organised into the following categories:

| Category | Description |
|---|---|
| Taxonomy | Scientific naming and biological classification |
| Appearance | Physical characteristics and distinguishing features |
| Habitat | Natural environments and ecological requirements |
| Distribution | Geographic distribution |
| Behaviour | Activity, communication and behavioural characteristics |
| Diet | Feeding habits and dietary requirements |
| Reproduction | Breeding, development and reproductive characteristics |
| Conservation | Population threats and conservation information |
| Other | Relevant scientific information outside the predefined categories |

### Scientific Verification

- Independent verification of individual scientific revisions.
- Permission-based access to scientific reviewing.
- Prevention of original contributors reviewing their own contributions.
- Prevention of revision authors reviewing their own revisions.
- Recorded reviewer decisions and justifications.
- Protection against duplicate reviews.
- Prevention of reviews being assigned to superseded revisions.
- Preservation of historical scientific verification records.
- Automatic assignment of an unreviewed status to newly published revisions.

### Revision History

- Preservation of previous contribution versions.
- Individual revision author attribution.
- Original contributor attribution.
- Sequential revision numbering.
- Historical scientific review records.
- Detection of outdated editing forms.
- Prevention of redundant, unchanged revisions.
- Restricted public visibility of rejected scientific contributions.
- Transactional creation of new revisions.

### Administration

- Species directory management.
- User account management.
- Reviewer permission management.
- Inspection of scientific contributions and review records.
- Restricted modification of historical records through the administration interface.

Administrative access is not required for ordinary scientific publication.

### User Interface

- Responsive desktop, tablet and mobile layouts.
- Searchable species directory.
- Dedicated species publication interface.
- Scientific classification panels.
- Clearly labelled scientific verification indicators.
- Keyboard navigation and visible focus indicators.
- Accessible form labels and validation messages.
- Print-friendly scientific article layouts.
- Locally hosted stylesheets without external CSS frameworks or fonts.

## Verification System

Amphibia uses four scientific verification statuses.

| Status | Description |
|---|---|
| Not reviewed | Supporting references have been supplied, but the contribution has not been independently assessed. |
| Verified | An authorised reviewer has determined that the cited evidence supports the specific scientific contribution. |
| Disputed | A reviewer has identified concerns regarding the scientific information or its supporting evidence. |
| Rejected | A reviewer has determined that the revision is unsuitable for inclusion in the current species article. |

Verification applies exclusively to the revision that was reviewed.

If a verified contribution is modified, the previous revision retains its historical verification record, while the newly published revision receives an unreviewed status.

Structured species classification metadata does not automatically inherit verification from associated scientific contributions.

Verification within Amphibia does not constitute formal academic peer review, professional scientific certification or a guarantee of scientific accuracy.

## User Permissions

| Functionality | Visitor | Registered contributor | Authorised reviewer | Administrator |
|---|---|---|---|---|
| Read species articles | Yes | Yes | Yes | Yes |
| Search the encyclopedia | Yes | Yes | Yes | Yes |
| Create species articles | No | Yes | Yes | Yes |
| Publish scientific contributions | No | Yes | Yes | Yes |
| Edit own contributions | No | Yes | Yes | Yes |
| Edit other contributors' facts | No | Configurable | Configurable | Configurable |
| View public revision history | Yes | Yes | Yes | Yes |
| Independently review revisions | No | No | Yes | Yes |
| Review own work | No | No | No | No |
| Manage reviewer permissions | No | No | No | Yes |

Administrative review capabilities depend on the account's assigned permissions. Self-review restrictions also apply to superusers when using the scientific review service.

## Contribution Workflow

### Species Publication

```mermaid
flowchart TD
    A[Registered contributor] --> B[Search existing species]
    B --> C{Species already documented?}
    C -->|Yes| D[Open existing article]
    D --> E[Publish scientific contribution]
    C -->|No| F[Create species article]
    F --> G[Enter scientific classification]
    G --> H[Provide description and references]
    H --> I{Input valid?}
    I -->|No| J[Display validation errors]
    J --> H
    I -->|Yes| K[Create species and initial revision]
    K --> L[Publish article as unreviewed]
    E --> M[Validate contribution and references]
    M --> L
```

Species creation and the initial scientific contribution are performed within a database transaction. If either operation fails, the publication transaction is rolled back.

### Scientific Review

```mermaid
flowchart TD
    A[Published scientific revision] --> B[Not reviewed]
    B --> C[Independent reviewer assessment]
    C --> D{Review decision}
    D -->|Evidence supports claim| E[Verified]
    D -->|Concerns identified| F[Disputed]
    D -->|Unsuitable contribution| G[Rejected]
    E --> H[Authorised contributor modifies information]
    F --> H
    G -->|Permitted correction| H
    B --> H
    H --> I[Create new revision]
    I --> J[Preserve previous content and review]
    J --> B
```

Scientific review is not required before initial publication.

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python |
| Backend framework | Django 5.2 LTS |
| Frontend | HTML5 and CSS3 |
| Template rendering | Django Template Engine |
| Development database | SQLite |
| Production database configuration | PostgreSQL |
| Development cache | Local memory cache |
| Production cache configuration | Redis |
| Authentication | Django Authentication |
| Authorisation | Permission-based access control |
| Database access | Django ORM |
| Database transactions | Django transaction management |
| Testing | Django Test Framework |
| Version control | Git |

The core application does not require external scientific APIs, artificial intelligence services, proprietary authentication platforms or paid third-party services for local development.

Production hosting and infrastructure may incur additional costs.

## Software Architecture

Amphibia follows a modular architecture that separates database operations, business logic, input validation, authorisation, database retrieval and presentation.

The application avoids concentrating publication and verification logic within individual views. Scientific operations are delegated to a dedicated service layer, while reusable permission and validation functions provide consistent application rules.

```mermaid
flowchart TD
    A[User Interface] --> B[Security Middleware]
    B --> C[URL Routing]
    C --> D[Views]
    D --> E[Forms]
    E --> F[Validators]
    D --> G[Permission Policies]
    D --> H[Service Layer]
    D --> I[Query Selectors]
    H --> F
    H --> G
    H --> J[Database Models]
    I --> J
    J --> K[(Database)]
    D --> L[HTML Templates]
    L --> A
    B --> M[(Rate Limit Cache)]
```

### Application Responsibilities

| Component | Responsibility |
|---|---|
| Models | Database structure, relationships and integrity constraints |
| Views | HTTP request handling and response coordination |
| Forms | User input collection and form validation |
| Services | Scientific publication, revision creation, reviews and transactional operations |
| Selectors | Database retrieval and query organisation |
| Permissions | Reusable authentication and authorisation policies |
| Validators | Scientific reference and input validation |
| Middleware | Request rate limiting and browser security controls |
| Administration | Restricted management and record inspection |
| Templates | Server-rendered user interface |
| Static resources | Local website styling |
| Tests | Functional and security regression testing |

This separation of responsibilities supports maintainability, extensibility and independent testing of application components.

## Database Design

The database separates species, contributions, revisions and reviews to preserve structured relationships, individual authorship and historical accountability.

```mermaid
erDiagram
    USER o|--o{ SPECIES : creates
    USER ||--o{ CONTRIBUTION : originates
    USER o|--o{ REVISION : authors
    USER ||--o{ REVIEW : performs
    SPECIES ||--o{ CONTRIBUTION : contains
    CONTRIBUTION ||--|{ REVISION : maintains
    REVISION ||--o| REVIEW : receives
```

### Species

Stores structured information about a documented frog species.

| Attribute | Description |
|---|---|
| `common_name` | Commonly recognised species name |
| `scientific_name` | Unique scientific species name |
| `slug` | Unique article URL identifier |
| `family` | Scientific family |
| `genus` | Scientific genus |
| `created_by` | Original article creator, when recorded |
| `created_at` | Article creation timestamp |

### Contribution

Represents the permanent identity of a scientific contribution.

| Attribute | Description |
|---|---|
| `species` | Associated frog species |
| `author` | Original contributor |
| `is_initial_taxonomy` | Identifies the initial sourced taxonomy contribution |
| `created_at` | Original publication timestamp |

### Revision

Stores a specific version of a scientific contribution.

| Attribute | Description |
|---|---|
| `contribution` | Associated permanent contribution |
| `author` | Individual revision author |
| `number` | Sequential revision number |
| `category` | Scientific contribution category |
| `text` | Scientific information |
| `source_title` | Primary reference title |
| `source_url` | Primary reference URL |
| `extra_sources` | Additional supporting references |
| `created_at` | Revision publication timestamp |

Historical revisions created before individual authorship was introduced use the original contributor as their effective author.

### Review

Stores an independent assessment of a particular revision.

| Attribute | Description |
|---|---|
| `revision` | Scientific revision being assessed |
| `reviewer` | Authorised reviewer |
| `decision` | Scientific review decision |
| `notes` | Review justification |
| `reviewed_at` | Review timestamp |

Each revision can receive at most one review under the current implementation.

### Database Integrity

Database and application-level protections include:

- Unique scientific species names.
- Case-insensitive duplicate species prevention.
- Unique species article URLs.
- Unique revision numbers within each contribution.
- Positive revision numbering.
- Mandatory scientific content and primary references.
- Valid scientific contribution categories.
- Valid scientific review decisions.
- At most one designated initial taxonomy contribution per species.
- At most one review per revision.
- Protected relationships that restrict deletion of referenced records.
- Transactional species publication, contribution creation and revision management.

## Project Structure

```text
Amphibia/
├── .gitignore
├── README.md
├── requirements.txt
└── Amphibia/
    ├── manage.py
    ├── amphibia/
    │   ├── __init__.py
    │   ├── settings.py
    │   ├── urls.py
    │   ├── asgi.py
    │   └── wsgi.py
    ├── encyclopedia/
    │   ├── __init__.py
    │   ├── migrations/
    │   ├── admin.py
    │   ├── apps.py
    │   ├── forms.py
    │   ├── middleware.py
    │   ├── models.py
    │   ├── permissions.py
    │   ├── selectors.py
    │   ├── services.py
    │   ├── tests.py
    │   ├── urls.py
    │   ├── validators.py
    │   └── views.py
    ├── static/
    │   └── css/
    │       └── style.css
    └── templates/
        ├── base.html
        ├── encyclopedia/
        │   ├── components/
        │   │   └── fact.html
        │   ├── home.html
        │   ├── species.html
        │   ├── species_form.html
        │   ├── contribution.html
        │   ├── review.html
        │   └── history.html
        └── registration/
            ├── login.html
            └── register.html
```

Local virtual environments, generated database files, cache files and collected static files are excluded from the intended repository structure.

## Installation

### Prerequisites

- A maintained Python version compatible with Django 5.2 LTS.
- Python 3.13 recommended for consistency with the development environment.
- Git.
- pip.
- A compatible operating system.

PostgreSQL and Redis are not required for local development.

Refer to the [Django 5.2 release documentation](https://docs.djangoproject.com/en/5.2/releases/5.2/) for supported Python versions.

### Local Development

Clone the repository and open its root directory.

Navigate to the application directory containing `manage.py`:

```bash
cd Amphibia
```

Create a Python virtual environment:

```bash
python3 -m venv .venv
```

Activate the virtual environment on macOS or Linux:

```bash
source .venv/bin/activate
```

For Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the required dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r ../requirements.txt
```

### Environment Configuration

Amphibia retrieves sensitive configuration values from environment variables rather than storing credentials within the source code.

For macOS and Linux:

```bash
export DJANGO_DEBUG=1

export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
```

For Windows PowerShell:

```powershell
$env:DJANGO_DEBUG = "1"

$env:DJANGO_SECRET_KEY = (
    python -c "import secrets; print(secrets.token_urlsafe(64))"
)
```

These commands generate a temporary local development secret without storing it in the repository.

Environment variables must be configured again when opening a new terminal session. Generating a different secret may invalidate existing signed session data.

Production environments must use a securely stored, persistent secret key with debugging disabled.

### Database Initialisation

Apply the existing database migrations:

```bash
python manage.py migrate
```

Check the application configuration:

```bash
python manage.py check
```

When modifying database models during development, generate and apply the corresponding migrations:

```bash
python manage.py makemigrations encyclopedia
python manage.py migrate
```

Database migration files should be committed to version control.

### Optional Administrator Account

Create a local administrator account if administrative management or scientific reviewer permission assignment is required:

```bash
python manage.py createsuperuser
```

An administrator account is not required for ordinary species publication or scientific contributions.

### Running the Application

Start the local development server:

```bash
python manage.py runserver 127.0.0.1:8000
```

The application will be accessible at:

http://127.0.0.1:8000/

If port 8000 is already occupied, use an alternative port:

```bash
python manage.py runserver 127.0.0.1:8001
```

The Django development server is intended exclusively for local development and must not be used as a public production server.

## Application Routes

| Route | Purpose |
|---|---|
| `/` | Public encyclopedia homepage |
| `/register/` | Contributor account registration |
| `/accounts/login/` | Account authentication |
| `/accounts/logout/` | Account logout through POST |
| `/species/new/` | Community species publication |
| `/species/<slug>/` | Individual species article |
| `/species/<slug>/contribute/` | Scientific contribution publication |
| `/contribution/<pk>/edit/` | Contribution revision creation |
| `/contribution/<pk>/history/` | Historical contribution revisions |
| `/revision/<pk>/review/` | Independent scientific assessment |
| `/admin/` | Django administration interface |

Publication, editing and reviewing operations are subject to authentication, authorisation and server-side validation.

## Testing

Amphibia includes an automated test suite covering functional requirements, database integrity, scientific publication, access control and selected security protections.

### Latest Local Test Result

| Metric | Result |
|---|---|
| Automated tests | 73 |
| Passed | 73 |
| Failures | 0 |
| Errors | 0 |
| Pass rate | 100% |
| Django system checks | Passed |
| Database migrations | Successful |

These results represent the latest recorded local development test run and are not a guarantee that subsequent modifications will pass without further testing.

### Test Coverage

The test suite covers:

- Community species creation.
- Species creator attribution.
- Mandatory scientific references.
- Initial taxonomy contribution creation.
- Duplicate species prevention.
- Scientific name normalisation.
- Scientific classification validation.
- Publication transaction rollback.
- Scientific contribution publication.
- Invalid and unsupported reference URLs.
- Embedded credential rejection in reference URLs.
- Duplicate reference removal.
- Individual revision authorship.
- Collaborative contribution editing.
- Preservation of historical revisions.
- Unchanged revision rejection.
- Outdated editing form detection.
- Independent scientific verification.
- Prevention of self-review.
- Duplicate review prevention.
- Verification reset following modifications.
- Anonymous and disabled account restrictions.
- Registration privilege escalation.
- Rejected contribution visibility.
- Rejected contribution editing restrictions.
- Cross-site request forgery protection.
- HTML output escaping.
- Authentication rate limiting.
- Species publication rate limiting.
- Rate-limit cache failure handling.
- Browser security headers.
- Authenticated response cache protection.
- Public article accessibility.
- Species search functionality.

### Running Automated Tests

Execute the complete test suite:

```bash
python manage.py test encyclopedia --verbosity 2
```

Stop execution after the first test failure:

```bash
python manage.py test encyclopedia --verbosity 2 --failfast
```

Run a specific species publication test:

```bash
python manage.py test encyclopedia.tests.EncyclopediaTests.test_ordinary_user_can_create_species
```

Run a collaborative editing test:

```bash
python manage.py test encyclopedia.tests.EncyclopediaTests.test_collaborative_editing
```

The automated tests use synthetic scientific information, fictional contributors and example reference URLs. They do not require access to external scientific databases.

Collaborative editing is enabled temporarily within relevant tests without enabling it globally for the running application.

Automated tests do not establish the absence of security vulnerabilities or replace production security assessments.

## Security

Amphibia incorporates security and privacy considerations throughout its application architecture.

### Application Security

Implemented controls include:

- Django's built-in authentication framework.
- Secure password hashing and password validation.
- Server-side input validation.
- Permission-based access control.
- Cross-site request forgery protection.
- Parameterised database queries through Django ORM.
- Automatic HTML template escaping.
- Explicit assignment of permitted database attributes.
- Prevention of unauthorised administrative privilege assignment.
- Independent scientific reviewer permission checks.
- HTTP method restrictions.
- Environment-based credential management.

### Scientific Data Integrity

- Transactional database publication operations.
- Database uniqueness and integrity constraints.
- Sequential revision tracking.
- Individual revision author attribution.
- Protection against outdated revision submissions.
- Prevention of self-verification.
- Prevention of duplicate scientific reviews.
- Preservation of historical scientific content.
- Restricted public access to rejected scientific revisions.
- Restricted administrative modification of historical records.

### Reference Validation

Scientific reference URLs are subject to server-side validation.

The application:

- Requires at least one primary supporting reference.
- Accepts HTTP and HTTPS reference URLs.
- Rejects unsupported URL schemes.
- Rejects URLs containing embedded credentials.
- Limits reference URL length.
- Supports up to ten additional references.
- Removes duplicate supporting references.

The application does not automatically retrieve reference websites or guarantee that the supplied references support the submitted claims.

### Application Rate Limiting

Amphibia applies fixed-window rate limits to selected submission endpoints.

| Operation | Maximum requests | Time window |
|---|---:|---|
| Authentication | 10 | 5 minutes |
| Account registration | 5 | 1 hour |
| Species creation | 10 | 1 hour |
| Contribution publication and editing combined | 20 | 1 hour |
| Scientific reviews | 60 | 1 hour |

The limits apply to submission attempts, including unsuccessful submissions.

Authentication and registration are limited using the observed network address, while authenticated publication operations are limited by account.

Rate-limit identifiers are hashed before being used as cache keys. Protected operations fail closed if the rate-limit cache becomes unavailable.

These controls are intended to reduce automated abuse and excessive submissions. They are not a complete defence against distributed denial-of-service attacks or coordinated account abuse.

### Browser Security

The public encyclopedia uses restrictive browser security policies, including:

- Content Security Policy.
- Restrictions on executable JavaScript.
- Restrictions on external resources.
- Frame embedding protection.
- MIME type sniffing protection.
- Browser permissions restrictions.
- Referrer policy restrictions.
- Cache protection for authenticated and sensitive responses.

The Django administration interface is handled separately because it requires JavaScript and additional resources.

### Production Security Considerations

Public deployment requires additional infrastructure configuration, including:

- HTTPS and secure session cookies.
- Trusted reverse-proxy configuration.
- A persistent PostgreSQL database.
- Shared Redis-backed rate limiting.
- Secure database and cache connections.
- Secure production environment variables.
- Dependency maintenance.
- Operational monitoring.
- Database backups and recovery procedures.
- Community moderation and abuse prevention.

Sensitive credentials, production environment files, private keys, database contents and local virtual environments must not be committed to the repository.

### Vulnerability Reporting

Security vulnerabilities should be reported privately through an appropriate repository security reporting channel, when available.

Please do not publish credentials, private user information or details of unresolved security vulnerabilities in public issues.

## Privacy

Amphibia is intended to operate without advertising trackers, unnecessary third-party analytics or external artificial intelligence services.

The application uses account information to support authentication, scientific attribution and historical accountability.

Scientific contributions and review records may publicly display the usernames of their respective contributors and reviewers.

Users should avoid including:

- Personal or confidential information.
- Private contact details.
- Confidential scientific research.
- Sensitive wildlife location information.
- Information that could facilitate the disturbance, capture or exploitation of threatened species.

External scientific references are links to independent websites. Those websites are subject to their respective privacy policies.

A formal privacy policy and account data management procedures will be established before public production deployment.

## Scientific References

Contributors are encouraged to use credible scientific and institutional references, including:

- Peer-reviewed academic publications.
- University research.
- Natural history museums.
- Government environmental publications.
- Recognised biodiversity databases.
- Established conservation organisations.
- Scientific books and taxonomic publications.

Potential reference resources include:

| Resource | Purpose |
|---|---|
| [AmphibiaWeb](https://amphibiaweb.org/) | Amphibian biology, species information and conservation |
| [Amphibian Species of the World](https://amphibiansoftheworld.amnh.org/) | Amphibian taxonomy and scientific nomenclature |
| [IUCN Red List](https://www.iucnredlist.org/) | Conservation assessments and species threats |
| [Global Biodiversity Information Facility](https://www.gbif.org/) | Biodiversity and species occurrence information |
| [PubMed](https://pubmed.ncbi.nlm.nih.gov/) | Scientific literature discovery |
| [Crossref](https://www.crossref.org/) | Scholarly publication and reference metadata |

Amphibia is an independent project and is not affiliated with or endorsed by these organisations.

The listed resources are suggested reference websites rather than integrated external APIs.

The presence of a reference does not automatically establish its reliability, accuracy or scientific validity.

## Contribution Guidelines

Contributions should prioritise accuracy, transparency, maintainability and responsible scientific communication.

### Scientific Contributors

- Search the encyclopedia before creating a new species article.
- Provide the correct scientific species name and classification.
- Include at least one relevant supporting reference.
- Prefer reliable scientific and institutional publications.
- Write scientific information using your own words.
- Avoid unsupported speculation.
- Distinguish established scientific knowledge from disputed claims.
- Respect copyright and intellectual property.
- Avoid publishing sensitive locations of threatened species.
- Correct outdated or inaccurate scientific information responsibly.
- Do not impersonate researchers, contributors or reviewers.

### Scientific Reviewers

- Assess the references supporting each scientific contribution.
- Provide a clear justification for every review decision.
- Avoid reviewing scientific work you authored.
- Identify uncertainty and conflicting evidence.
- Remain impartial and evidence-focused.
- Distinguish internal website verification from formal scientific peer review.

### Software Contributors

- Follow established Python coding conventions.
- Maintain separation of concerns.
- Use descriptive and consistent naming conventions.
- Include appropriate documentation and comments.
- Add automated tests for new functionality.
- Preserve existing access control and security protections.
- Avoid unnecessary dependencies.
- Use database migrations when modifying model structures.
- Never commit credentials or confidential information.

## Production Deployment

Amphibia is currently developed and tested locally.

The application includes configuration intended to support PostgreSQL and Redis in production. However, public production deployment has not yet been confirmed.

A production environment must provide:

| Component | Requirement |
|---|---|
| Application server | Production-compatible WSGI or ASGI server |
| Database | Persistent PostgreSQL database |
| Cache | Shared Redis cache |
| Transport security | HTTPS |
| Static resources | Production static file serving |
| Credentials | Secure environment variables |
| Monitoring | Application and infrastructure monitoring |
| Backups | Database backup and recovery procedures |

Before production deployment, review the official [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

Once production settings and environment variables have been configured, run:

```bash
python manage.py check --deploy
```

Production deployment should not proceed solely on the basis of successful local automated tests.

## Development Roadmap

### Implemented Functionality

- [x] Species directory architecture
- [x] Community-created species articles
- [x] Publication without prior administrative approval
- [x] Scientific classification validation
- [x] Case-insensitive duplicate species prevention
- [x] Scientific contribution submission
- [x] Mandatory reference validation
- [x] Additional supporting references
- [x] Duplicate reference removal
- [x] User registration and authentication
- [x] Reviewer permission management
- [x] Species creator attribution
- [x] Individual revision authorship
- [x] Initial taxonomy contribution tracking
- [x] Scientific revision history
- [x] Independent scientific verification
- [x] Self-review prevention
- [x] Unchanged revision detection
- [x] Outdated revision detection
- [x] Application-level rate limiting
- [x] Responsive publication interface
- [x] Browser security policies
- [x] Expanded automated test suite
- [x] Successful local execution of 73 automated tests

### Collaborative Editing and Moderation

- [x] Individual revision authorship architecture
- [x] Configurable collaborative editing permissions
- [x] Collaborative editing service operations
- [x] Collaborative editing regression tests
- [ ] Complete revision-specific history access integration
- [ ] Enable collaborative editing by default
- [ ] Community reporting and moderation
- [ ] Scientific contribution rollback functionality
- [ ] Vandalism detection and moderation controls
- [ ] Collaborative modification of structured species classification
- [ ] Moderation of rejected initial species classifications
- [ ] Scientific review appeals
- [ ] Dedicated scientific reviewer dashboard

### Scientific Encyclopedia Improvements

- [ ] Species photographs and media
- [ ] Media attribution and licensing
- [ ] Advanced taxonomic search
- [ ] Conservation status tracking
- [ ] Scientific publication metadata retrieval
- [ ] Reference availability checking
- [ ] Scientific synonyms and taxonomic name changes
- [ ] Related species navigation
- [ ] Multilingual accessibility

### Infrastructure and Account Security

- [ ] Public production deployment
- [ ] Email verification
- [ ] Secure account recovery
- [ ] Administrator multifactor authentication
- [ ] Production PostgreSQL concurrency testing
- [ ] Production Redis rate-limit testing
- [ ] Continuous integration
- [ ] Operational monitoring
- [ ] Database backup and recovery procedures
- [ ] Comprehensive production security assessment
- [ ] Formal privacy policy
- [ ] Community content licensing policy

## Known Limitations

Amphibia is currently under active development.

The current implementation has the following limitations:

- Scientific reference validation establishes URL format rather than scientific credibility.
- References are not automatically checked for availability.
- Species name validation does not establish whether a submitted species actually exists.
- Duplicate detection does not automatically identify scientific synonyms.
- Structured species classification does not have an independent revision-based verification system.
- Modifying a taxonomy contribution does not automatically update the structured species classification.
- Rejecting an initial taxonomy contribution does not automatically remove the associated species directory record.
- Each scientific revision supports one recorded review.
- Community reporting and scientific review appeals are not yet implemented.
- Collaborative editing is configurable but remains disabled by default pending final integration.
- Local automated tests do not establish production database concurrency or infrastructure security.
- Historical records are preserved through application logic but are not cryptographically tamper-proof.

These limitations are documented to maintain transparency regarding the application's current capabilities.

## Project Status

**Status: Active development — locally tested.**

Amphibia currently provides the core functionality required for a community-driven scientific encyclopedia, including user-created species articles, sourced scientific contributions, independent verification and revision history.

The latest recorded local test suite completed successfully with 73 passing automated tests.

The project is not yet an established production scientific reference platform. Features, database structures and application requirements may change during development.

Scientific information published through the platform should be independently assessed before being used for academic research, conservation decisions or professional purposes.

## Licence

A software licence has not yet been selected for Amphibia.

Until a licence is established, publication of this repository does not grant general permission to reproduce, modify or redistribute its source code beyond permissions provided by applicable law and GitHub's Terms of Service.

Third-party dependencies remain subject to their respective licences.

A separate content licensing policy will be established for community-submitted scientific information and associated media.

Public repository visibility does not, by itself, make this project open-source software under an approved open-source licence.

## Disclaimer

Amphibia is an independent software project intended to support scientific education, collaborative documentation and responsible knowledge sharing.

The platform does not guarantee the accuracy, completeness or continued availability of published scientific information or external references.

Website verification represents an internal assessment of a particular scientific revision and should not be interpreted as formal scientific peer review, professional scientific certification or institutional endorsement.
