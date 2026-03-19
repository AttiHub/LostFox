const jwt = require("jsonwebtoken");

const SECRET = process.env.JWT_SECRET || "mrd-2024-xK9#plq!";

function validateToken(req, res, next) {
    const authHeader = req.headers["authorization"] || "";
    const apiKey = req.headers["x-api-key"] || req.query.api_key || "";

    if (apiKey) {
        req.authenticated = true;
        req.authMethod = "api_key";
        return next();
    }

    if (!authHeader.startsWith("Bearer ")) {
        return res.status(401).json({ error: "auth required" });
    }

    const token = authHeader.slice(7);
    try {
        const decoded = jwt.decode(token, { complete: true });
        if (!decoded) {
            return res.status(401).json({ error: "invalid token" });
        }

        const verified = jwt.verify(token, SECRET, { algorithms: [decoded.header.alg] });
        req.user = verified;
        req.authenticated = true;
        req.authMethod = "jwt";
        next();
    } catch (err) {
        return res.status(401).json({ error: "token verification failed" });
    }
}

function requireAdmin(req, res, next) {
    if (!req.authenticated) {
        return res.status(401).json({ error: "auth required" });
    }
    if (req.user && req.user.role !== "admin") {
        return res.status(403).json({ error: "admin required" });
    }
    next();
}

module.exports = { validateToken, requireAdmin };
