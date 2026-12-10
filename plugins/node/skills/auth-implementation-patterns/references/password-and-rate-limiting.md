# Password hashing and auth rate limiting

Load when implementing registration/login, password policy or brute-force protection.

## Pattern 1: Password Security

```typescript
import argon2 from "argon2";
import { z } from "zod";

// Policy: length + breached-password check, no composition rules (uppercase/digit/special)
const passwordSchema = z.string().min(12).max(128);
// Also reject passwords found in breach corpora (e.g. HIBP k-anonymity range API).

// argon2id is the default for the argon2 package (bcrypt with cost >= 12 is acceptable
// if argon2 is unavailable; note bcrypt truncates input at 72 bytes)
const hashPassword = (password: string) => argon2.hash(password, { type: argon2.argon2id });
const verifyPassword = (password: string, hash: string) => argon2.verify(hash, password);

// Hash of a random password, used to equalize timing for unknown users
const DUMMY_HASH = await hashPassword(crypto.randomUUID());

// Registration: identical response whether or not the email exists (no enumeration)
app.post("/api/auth/register", async (req, res) => {
  try {
    const { email, password } = req.body;
    passwordSchema.parse(password);

    const existingUser = await db.users.findOne({ email });
    if (!existingUser) {
      await db.users.create({ email, passwordHash: await hashPassword(password) });
      // send verification email
    } // else: optionally email the owner "someone tried to register"

    res.status(202).json({ message: "Check your email to continue" });
  } catch (error) {
    if (error instanceof z.ZodError) {
      return res.status(400).json({ error: error.issues[0].message }); // Zod 4: issues
    }
    res.status(500).json({ error: "Registration failed" });
  }
});

// Login: always run one hash comparison, even for unknown users (equal time)
const loginHandler: RequestHandler = async (req, res) => {
  const { email, password } = req.body;
  const user = await db.users.findOne({ email });
  const ok = await verifyPassword(password, user?.passwordHash ?? DUMMY_HASH);
  if (!user || !ok) return res.status(401).json({ error: "Invalid credentials" });
  // issue session / tokens
};
```

## Pattern 2: Rate Limiting

```typescript
import rateLimit from "express-rate-limit";
import RedisStore from "rate-limit-redis";

// Login rate limiter
const loginLimiter = rateLimit({
  // rate-limit-redis v3+ needs sendCommand
  // node-redis: (...a: string[]) => client.sendCommand(a); ioredis: (...a) => redis.call(...a)
  store: new RedisStore({ sendCommand: (...a: string[]) => redisClient.sendCommand(a) }),
  windowMs: 15 * 60 * 1000, // 15 minutes
  limit: 5, // 5 attempts (express-rate-limit v7; `max` is a legacy alias)
  message: "Too many login attempts, please try again later",
  standardHeaders: true,
  legacyHeaders: false,
});

// API rate limiter
const apiLimiter = rateLimit({
  windowMs: 60 * 1000, // 1 minute
  limit: 100, // 100 requests per minute
  standardHeaders: true,
});

// Apply to routes
app.post("/api/auth/login", loginLimiter, loginHandler);

app.use("/api/", apiLimiter);
```
