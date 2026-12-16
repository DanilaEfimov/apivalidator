# Pages

The `pages` package provides the web interface of APIValidator. It defines the application pages, handles navigation between them, and controls access to the dashboard.

The package uses Django class-based views to render HTML templates. It does not implement the underlying API operations or authentication mechanisms. Instead, it relies on the `devices` package to verify active device sessions and redirects unauthenticated visitors to the login flow.

## Responsibilities

The package is responsible for:

- Providing the public home page.
- Handling navigation to the device authentication flow.
- Rendering the dashboard and its sections.
- Restricting dashboard access to authenticated devices.
- Providing a consistent set of routes for the web interface.

Business logic and data management are delegated to the corresponding application packages. The `pages` package acts as the presentation layer connecting the web interface to the rest of the application.

## Package structure

| File or directory | Responsibility |
|---|---|
| `views.py` | Page views and access control |
| `urls.py` | Web interface route configuration |
| `templates/` | HTML templates |
| `screenshots/` | Documentation screenshots |

## URL configuration

The package defines the following routes:

| Method | URL | View | Description |
|---|---|---|---|
| GET | `/` | `HomeView` | Public home page |
| GET | `/login/` | `LoginView` | Device session check and login routing |
| GET | `/dashboard/` | `DashboardView` | Dashboard overview |
| GET | `/dashboard/rules/` | `RulesView` | Rule management page |
| GET | `/dashboard/playground/` | `PlaygroundView` | Rule testing playground |
| GET | `/dashboard/devices/` | `DevicesView` | Device management page |
| GET | `/dashboard/checks/` | `ChecksView` | Validation check history |

The routes are registered without additional application-specific prefixes in this package. Their final URLs depend on how `pages.urls` is included in the main Django URL configuration.

## Page views

The package uses Django class-based views to render the corresponding templates.

| View | Template | Purpose |
|---|---|---|
| `HomeView` | `pages/home.html` | Public landing page |
| `DashboardView` | `pages/dashboard.html` | Dashboard overview |
| `RulesView` | `pages/rules.html` | Rule management |
| `PlaygroundView` | `pages/playground.html` | Rule testing |
| `DevicesView` | `pages/devices.html` | Device management |
| `ChecksView` | `pages/checks.html` | Check history |

`HomeView` is publicly accessible.

The dashboard views inherit from Django's `TemplateView` and render their corresponding templates. Access control is implemented in their `dispatch()` methods.

## Authentication and access control

The web interface uses device-based sessions rather than API keys for browser authentication.

The package delegates session verification to `has_active_session()` from `apivalidator.devices.services`.

This function is used to determine whether the current browser has a valid device session.

### Login flow

`LoginView` checks the current session when the login page is requested.

The behavior depends on the session state:

- If an active device session exists, the visitor is redirected to the dashboard.
- Otherwise, the visitor is redirected to the device registration flow.

The registration view itself belongs to the `devices` package.

### Protected pages

The following views require an active device session:

- `DashboardView`
- `RulesView`
- `PlaygroundView`
- `DevicesView`
- `ChecksView`

Each view overrides `dispatch()` and performs the session check before delegating request processing to its parent implementation.

If the session is missing or invalid, the visitor is redirected to `/login/`.

This ensures that dashboard pages cannot be accessed through direct navigation without an active device session.

## Dashboard

The dashboard provides access to the main application sections.

It is organized into several pages, each corresponding to a specific application area.

### Overview

The dashboard overview provides the main entry point to the authenticated web interface.

![Dashboard overview](screenshots/overview_screen.png)

### Rules

The rules page provides access to the peer's validation rule management interface.

![Rules page](screenshots/rules_screen.png)

The underlying rule operations are implemented by the `rules` package.

### Playground

The playground provides a web interface for testing validation rules against HTTP requests.

![Playground page](screenshots/playground_screen.png)

Request processing and rule evaluation are delegated to the `checks` package.

### Devices

The devices page provides access to the management of trusted browser devices.

![Devices page](screenshots/devices_screen.png)

Device registration, session handling, and device lifecycle operations are implemented by the `devices` package.

### Checks

The checks page provides access to previously submitted validation checks.

![Failed validation check](screenshots/failed_check_screen.png)

The underlying check records and validation operations are managed by the `checks` package.

## Dependencies

The `pages` package directly depends on:

| Package | Purpose |
|---|---|
| `devices` | Device session verification and registration routing |

The remaining application functionality is accessed through the corresponding web pages and their associated application endpoints.

## Implementation notes

The package intentionally keeps its views lightweight.

Page views are responsible for selecting templates, checking access conditions, and handling navigation. They do not duplicate the business logic of the API, device management, rule processing, or request evaluation subsystems.

This separation allows the web interface to remain independent of the internal implementation of the application's main services.