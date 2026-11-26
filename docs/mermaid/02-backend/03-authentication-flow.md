# 03 · Authentication and authorization (user-service)

**What this shows:** how a user registers, logs in, stays logged in, and logs out, and how every other service trusts a token without calling user-service.

Key facts:

- Passwords are hashed with **BCrypt**; the plain password never leaves the request.
- **Access token:** JWT signed with **RS256**, valid **15 minutes**, held only in browser memory.
- **Refresh token:** random opaque value, stored **hashed** in `refresh_token`, sent as an **HttpOnly, Secure, SameSite cookie**, **rotated on every use**.
- **Verification everywhere else:** the public key from `/.well-known/jwks.json`, cached.

## 3.1 Register

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Angular (AuthState)
    participant G as gateway
    participant S as user-service
    participant DB as users_db
    participant K as Kafka

    U->>W: Fill the register form
    W->>W: Client validation (email, password strength)
    W->>G: POST /api/v1/auth/register
    G->>G: Rate limit per IP (stricter on /auth/**)
    G->>S: Forward
    S->>S: Bean Validation + password policy
    S->>DB: Email already exists?
    alt Email taken
        S-->>W: 409 ProblemDetail "email already registered"
    else New user
        S->>S: BCrypt hash the password
        rect rgb(235, 245, 255)
        Note over S,DB: One transaction
        S->>DB: INSERT app_user (status ACTIVE)
        S->>DB: INSERT user_role (ANALYST)
        S->>DB: INSERT outbox_event UserRegistered
        end
        S-->>W: 201 Created (no token, user must log in)
        S--)K: Outbox poller publishes users.changed
    end
```

## 3.2 Login with lockout protection

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant W as Angular (AuthState)
    participant G as gateway
    participant S as user-service
    participant DB as users_db

    U->>W: Email + password
    W->>G: POST /api/v1/auth/login
    G->>G: Strict rate limit on login (per IP and per email)
    G->>S: Forward
    S->>DB: Load app_user by email
    alt Unknown email
        S-->>W: 401 "invalid credentials" (same message as a wrong password)
    else Account locked and locked_until in the future
        S-->>W: 423 "account locked, try again later"
    else Password does not match
        S->>DB: failed_attempts + 1, lock for 15 min when it reaches 5
        S-->>W: 401 "invalid credentials"
    else Password matches
        S->>DB: Reset failed_attempts, set last_login_at
        S->>S: Sign access JWT with the private RSA key<br/>sub, name, roles, iss, iat, exp = now + 15 min
        S->>S: Create a random refresh token, new family_id
        S->>DB: INSERT refresh_token (token_hash, family_id, expires_at)
        S-->>W: 200 { accessToken, expiresIn }<br/>Set-Cookie: refresh token, HttpOnly, Secure, SameSite=Strict
        W->>W: Keep the access token in NgXs state (memory only)
        W->>W: Schedule a silent refresh shortly before expiry
    end
```

## 3.3 Refresh token rotation and theft detection

```mermaid
flowchart TD
    start(["POST /api/v1/auth/refresh<br/>cookie: refresh token"]) --> hash["Hash the presented token"]
    hash --> find{"Found in refresh_token?"}
    find -->|"no"| r401["401, clear cookie, force login"]
    find -->|"yes"| revoked{"Already revoked or<br/>replaced?"}
    revoked -->|"yes: someone reused an old token"| theft["Revoke the WHOLE family_id<br/>log a security event<br/>publish UserTokenReuse audit event"]
    theft --> r401
    revoked -->|"no"| expired{"Expired?"}
    expired -->|"yes"| r401
    expired -->|"no"| user{"User still ACTIVE?"}
    user -->|"no, locked or disabled"| r401
    user -->|"yes"| rotate["Mark old token replaced_by = new id<br/>insert new token, same family_id"]
    rotate --> issue["Sign a new 15-minute access JWT"]
    issue --> ok(["200 new access token<br/>Set-Cookie: new refresh token"])
```

## 3.4 How other services verify a token (no call to user-service per request)

```mermaid
sequenceDiagram
    autonumber
    participant W as Browser
    participant G as gateway
    participant C as claims-service
    participant S as user-service

    Note over G,S: At startup and when a new key id appears
    G->>S: GET /.well-known/jwks.json
    S-->>G: Public keys { kid, n, e }
    C->>S: GET /.well-known/jwks.json
    S-->>C: Public keys

    Note over W,C: Every request
    W->>G: GET /api/v1/claims/123  Bearer eyJ...
    G->>G: Verify signature with cached key (kid), check exp and iss
    alt Invalid or expired
        G-->>W: 401
    else Valid
        G->>C: Forward with the same Authorization header
        C->>C: Resource server verifies again (defence in depth)
        C->>C: Map "roles" claim to authorities, check @PreAuthorize
        C-->>W: 200 or 403
    end
```

## 3.5 Logout

```mermaid
sequenceDiagram
    autonumber
    participant W as Angular
    participant G as gateway
    participant S as user-service
    participant DB as users_db

    W->>G: POST /api/v1/auth/logout (refresh cookie)
    G->>S: Forward
    S->>DB: Set revoked_at on the refresh token
    S-->>W: 204, Set-Cookie with an expired refresh cookie
    W->>W: Dispatch Logout, clear AuthState, go to the landing page
    Note over W,S: The access token stays valid until it expires (at most 15 minutes)
```

## Roles and what they can do

| Role | Can |
| --- | --- |
| ANALYST | Read claims, work assigned claims, change status, check eligibility, add notes |
| SUPERVISOR | Everything an analyst can, plus bulk assign/status, approvals above the threshold, dashboard |
| ADMIN | Manage users and roles, lock and unlock, reference data, read the full audit log |
