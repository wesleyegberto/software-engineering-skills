# Sessions and OAuth2 / social login

Load when implementing cookie sessions (Express + Redis) or OAuth2 with Passport.

## Pattern 1: Express Session

```typescript
import session from "express-session";
import { RedisStore } from "connect-redis"; // v8 named export; v7 uses `import RedisStore from "connect-redis"`
import { createClient } from "redis";

// Setup Redis for session storage
const redisClient = createClient({
  url: process.env.REDIS_URL,
});
await redisClient.connect();

app.use(
  session({
    store: new RedisStore({ client: redisClient }),
    secret: process.env.SESSION_SECRET!,
    resave: false,
    saveUninitialized: false,
    cookie: {
      secure: process.env.NODE_ENV === "production", // HTTPS only
      httpOnly: true, // No JavaScript access
      maxAge: 24 * 60 * 60 * 1000, // 24 hours
      // "strict" is the safest CSRF default but drops the cookie on the redirect back
      // from an OAuth provider (first request looks logged out); use "lax" for OAuth flows.
      sameSite: "lax",
    },
  }),
);

// Login
app.post("/api/auth/login", async (req, res) => {
  const { email, password } = req.body;

  const user = await db.users.findOne({ email });
  if (!user || !(await verifyPassword(password, user.passwordHash))) {
    return res.status(401).json({ error: "Invalid credentials" });
  }

  // Regenerate the session id on login (prevents session fixation)
  req.session.regenerate((err) => {
    if (err) return res.status(500).json({ error: "Login failed" });
    req.session.userId = user.id;
    req.session.role = user.role;
    req.session.save(() =>
      res.json({ user: { id: user.id, email: user.email, role: user.role } }),
    );
  });
});

// Session middleware
function requireAuth(req: Request, res: Response, next: NextFunction) {
  if (!req.session.userId) {
    return res.status(401).json({ error: "Not authenticated" });
  }
  next();
}

// Protected route
app.get("/api/profile", requireAuth, async (req, res) => {
  const user = await db.users.findById(req.session.userId);
  res.json({ user });
});

// Logout
app.post("/api/auth/logout", (req, res) => {
  req.session.destroy((err) => {
    if (err) {
      return res.status(500).json({ error: "Logout failed" });
    }
    res.clearCookie("connect.sid");
    res.json({ message: "Logged out successfully" });
  });
});
```

## OAuth2 / Social Login

## Pattern 1: OAuth2 with Passport.js

```typescript
import passport from "passport";
import { Strategy as GoogleStrategy } from "passport-google-oauth20";
import { Strategy as GitHubStrategy } from "passport-github2";

// Google OAuth
passport.use(
  new GoogleStrategy(
    {
      clientID: process.env.GOOGLE_CLIENT_ID!,
      clientSecret: process.env.GOOGLE_CLIENT_SECRET!,
      callbackURL: "/api/auth/google/callback",
      state: true, // CSRF protection for the OAuth flow (use `pkce: true` + state where supported)
    },
    async (accessToken, refreshToken, profile, done) => {
      try {
        // Find or create user. Link by provider id only: never auto-link to an existing
        // account by email (account takeover), unless the provider marks the email verified
        // and the user confirms.
        let user = await db.users.findOne({
          googleId: profile.id,
        });

        if (!user) {
          user = await db.users.create({
            googleId: profile.id,
            email: profile.emails?.[0]?.value,
            name: profile.displayName,
            avatar: profile.photos?.[0]?.value,
          });
        }

        return done(null, user);
      } catch (error) {
        return done(error, undefined);
      }
    },
  ),
);

// Routes
app.get(
  "/api/auth/google",
  passport.authenticate("google", {
    scope: ["profile", "email"],
  }),
);

app.get(
  "/api/auth/google/callback",
  passport.authenticate("google", { session: false }),
  (req, res) => {
    // Never put tokens in the redirect URL (history, logs, Referer leaks).
    // Set an httpOnly cookie, or redirect with a one-time code that the frontend
    // exchanges via POST for the tokens.
    const tokens = generateTokens(req.user.id, req.user.email, req.user.role);
    res.cookie("refresh_token", tokens.refreshToken, {
      httpOnly: true, secure: true, sameSite: "lax", path: "/api/auth",
    });
    res.redirect(`${process.env.FRONTEND_URL}/auth/callback`);
  },
);
```

