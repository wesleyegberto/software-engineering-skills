# JWT access and refresh tokens

Load when implementing token-based auth (generation, verification middleware, refresh rotation).

Snippets are illustrative; the rules in SKILL.md win (pinned algorithms, short-lived access tokens, refresh rotation with reuse detection).

```typescript
// JWT structure: header.payload.signature
import jwt from "jsonwebtoken";
import { Request, Response, NextFunction } from "express";

interface JWTPayload {
  userId: string;
  email: string;
  role: string;
  iat: number;
  exp: number;
}

// Generate JWT
function generateTokens(userId: string, email: string, role: string) {
  const accessToken = jwt.sign(
    { userId, email, role },
    process.env.JWT_SECRET!,
    { expiresIn: "15m", issuer: ISS, audience: AUD, algorithm: "HS256" }, // Short-lived
  );

  const refreshToken = jwt.sign(
    { userId },
    process.env.JWT_REFRESH_SECRET!,
    { expiresIn: "7d" }, // Long-lived
  );

  return { accessToken, refreshToken };
}

// Verify JWT
function verifyToken(token: string): JWTPayload {
  try {
    return jwt.verify(token, process.env.JWT_SECRET!, {
      algorithms: ["HS256"], // always pin; never trust the token header
      issuer: ISS,
      audience: AUD,
    }) as JWTPayload;
  } catch (error) {
    if (error instanceof jwt.TokenExpiredError) {
      throw new Error("Token expired");
    }
    if (error instanceof jwt.JsonWebTokenError) {
      throw new Error("Invalid token");
    }
    throw error;
  }
}

// Middleware
function authenticate(req: Request, res: Response, next: NextFunction) {
  const authHeader = req.headers.authorization;
  if (!authHeader?.startsWith("Bearer ")) {
    return res.status(401).json({ error: "No token provided" });
  }

  const token = authHeader.substring(7);
  try {
    const payload = verifyToken(token);
    req.user = payload; // Attach user to request
    next();
  } catch (error) {
    return res.status(401).json({ error: "Invalid token" });
  }
}

// Usage
app.get("/api/profile", authenticate, (req, res) => {
  res.json({ user: req.user });
});
```

## Pattern 2: Refresh Token Flow (rotation + reuse detection)

Store a deterministic `sha256(refreshToken)`, not a salted bcrypt/argon hash: the row must be looked up by value. Refresh tokens are high-entropy, so a fast hash is fine.

```typescript
import { createHash, randomUUID } from "node:crypto";

const sha256 = (v: string) => createHash("sha256").update(v).digest("hex");
// Row: { tokenHash, userId, familyId, expiresAt }

class RefreshTokenService {
  private async issue(userId: string, familyId = randomUUID()) {
    const refreshToken = jwt.sign({ userId, familyId }, process.env.JWT_REFRESH_SECRET!, {
      expiresIn: "7d", algorithm: "HS256", issuer: ISS, audience: AUD,
    });
    await db.refreshTokens.create({
      tokenHash: sha256(refreshToken),
      userId,
      familyId,
      expiresAt: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000),
    });
    return refreshToken;
  }

  async login(userId: string) {
    return this.issue(userId);
  }

  // Rotate on every use: delete the old row, issue and store a new token
  async refresh(refreshToken: string) {
    let payload: { userId: string; familyId: string };
    try {
      payload = jwt.verify(refreshToken, process.env.JWT_REFRESH_SECRET!, {
        algorithms: ["HS256"], issuer: ISS, audience: AUD,
      }) as typeof payload;
    } catch {
      throw new Error("Invalid refresh token");
    }

    const deleted = await db.refreshTokens.deleteOne({
      tokenHash: sha256(refreshToken),
      expiresAt: { $gt: new Date() },
    }); // atomic: only one concurrent request can consume the token

    if (!deleted) {
      // Unknown or already-used token => possible theft: revoke the whole family
      await db.refreshTokens.deleteMany({ familyId: payload.familyId });
      throw new Error("Refresh token reuse detected");
    }

    const user = await db.users.findById(payload.userId);
    if (!user) throw new Error("User not found");

    const accessToken = jwt.sign(
      { userId: user.id, email: user.email, role: user.role },
      process.env.JWT_SECRET!,
      { expiresIn: "15m", algorithm: "HS256", issuer: ISS, audience: AUD },
    );
    return { accessToken, refreshToken: await this.issue(user.id, payload.familyId) };
  }

  async revoke(refreshToken: string) {
    await db.refreshTokens.deleteOne({ tokenHash: sha256(refreshToken) });
  }

  // Logout all devices
  async revokeAllUserTokens(userId: string) {
    await db.refreshTokens.deleteMany({ userId });
  }
}

// Prefer an httpOnly cookie over req.body for the refresh token
const cookieOpts = {
  httpOnly: true, secure: true, sameSite: "strict" as const,
  path: "/api/auth", maxAge: 7 * 24 * 60 * 60 * 1000,
};

app.post("/api/auth/refresh", async (req, res) => {
  try {
    const { accessToken, refreshToken } = await refreshTokenService.refresh(
      req.cookies.refresh_token, // needs cookie-parser
    );
    res.cookie("refresh_token", refreshToken, cookieOpts);
    res.json({ accessToken });
  } catch {
    res.status(401).json({ error: "Invalid refresh token" });
  }
});

app.post("/api/auth/logout", authenticate, async (req, res) => {
  await refreshTokenService.revoke(req.cookies.refresh_token);
  res.clearCookie("refresh_token", { path: "/api/auth" });
  res.json({ message: "Logged out successfully" });
});
```
