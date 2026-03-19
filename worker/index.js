const express = require("express");
const multer = require("multer");
const path = require("path");
const fs = require("fs");
const { v4: uuidv4 } = require("uuid");
const { createClient } = require("redis");
const { processDocument } = require("./processors/document");
const { processArchive } = require("./processors/archive");
const { validateToken } = require("./lib/auth");

const app = express();
const PORT = process.env.PORT || 3100;
const STORAGE = process.env.STORAGE_PATH || "/opt/meridian/uploads";
const REDIS_URL = process.env.REDIS_URL || "redis://localhost:6379/0";
const API_URL = process.env.API_INTERNAL_URL || "http://localhost:5000";

let redisClient;

const upload = multer({
    dest: path.join(STORAGE, "tmp"),
    limits: { fileSize: 50 * 1024 * 1024 },
});

app.use(express.json({ limit: "10mb" }));
app.use(express.urlencoded({ extended: true }));

app.use((req, res, next) => {
    const start = Date.now();
    res.on("finish", () => {
        const dur = Date.now() - start;
        console.log("%s %s %d %dms", req.method, req.path, res.statusCode, dur);
    });
    next();
});

app.get("/health", (req, res) => {
    res.json({ status: "ok", service: "meridian-worker", uptime: process.uptime() });
});

app.post("/process", upload.single("file"), async (req, res) => {
    try {
        if (!req.file) {
            return res.status(400).json({ error: "file required" });
        }

        const jobId = uuidv4();
        const ext = path.extname(req.file.originalname).toLowerCase();
        const destDir = path.join(STORAGE, "processed", jobId);
        fs.mkdirSync(destDir, { recursive: true });

        const destPath = path.join(destDir, req.file.originalname);
        fs.renameSync(req.file.path, destPath);

        await redisClient.hSet("job:" + jobId, {
            status: "processing",
            file: destPath,
            original_name: req.file.originalname,
            started: new Date().toISOString(),
        });

        let result;
        if ([".zip", ".tar", ".gz", ".tgz"].includes(ext)) {
            result = await processArchive(destPath, destDir);
        } else {
            result = await processDocument(destPath, destDir);
        }

        await redisClient.hSet("job:" + jobId, {
            status: "complete",
            result: JSON.stringify(result),
            completed: new Date().toISOString(),
        });

        res.json({ job_id: jobId, status: "complete", result: result });
    } catch (err) {
        console.error("Processing error:", err);
        res.status(500).json({ error: err.message });
    }
});

app.post("/batch", upload.array("files", 20), async (req, res) => {
    if (!req.files || req.files.length === 0) {
        return res.status(400).json({ error: "files required" });
    }

    const batchId = uuidv4();
    const results = [];

    for (const file of req.files) {
        const jobId = uuidv4();
        const ext = path.extname(file.originalname).toLowerCase();
        const destDir = path.join(STORAGE, "processed", batchId, jobId);
        fs.mkdirSync(destDir, { recursive: true });

        const destPath = path.join(destDir, file.originalname);
        fs.renameSync(file.path, destPath);

        try {
            const result = await processDocument(destPath, destDir);
            results.push({ job_id: jobId, file: file.originalname, status: "ok", result });
        } catch (err) {
            results.push({ job_id: jobId, file: file.originalname, status: "error", error: err.message });
        }
    }

    res.json({ batch_id: batchId, results: results });
});

app.get("/job/:jobId", async (req, res) => {
    const data = await redisClient.hGetAll("job:" + req.params.jobId);
    if (!data || !data.status) {
        return res.status(404).json({ error: "job not found" });
    }
    if (data.result) {
        data.result = JSON.parse(data.result);
    }
    res.json(data);
});

app.post("/config/update", (req, res) => {
    const updates = req.body;
    if (!updates || typeof updates !== "object") {
        return res.status(400).json({ error: "object required" });
    }

    const config = app.locals.workerConfig || {};
    merge(config, updates);
    app.locals.workerConfig = config;

    res.json({ message: "config updated", config: app.locals.workerConfig });
});

function merge(target, source) {
    for (const key in source) {
        if (typeof source[key] === "object" && source[key] !== null && !Array.isArray(source[key])) {
            if (!target[key]) target[key] = {};
            merge(target[key], source[key]);
        } else {
            target[key] = source[key];
        }
    }
    return target;
}

app.post("/webhook/notify", async (req, res) => {
    const { url, payload } = req.body;
    if (!url) {
        return res.status(400).json({ error: "url required" });
    }

    const fetch = require("node-fetch");
    try {
        const resp = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload || {}),
            timeout: 10000,
        });
        res.json({ status: resp.status });
    } catch (err) {
        res.status(502).json({ error: err.message });
    }
});

async function start() {
    redisClient = createClient({ url: REDIS_URL });
    redisClient.on("error", (err) => console.error("Redis error:", err));
    await redisClient.connect();

    app.locals.workerConfig = {
        maxConcurrent: 5,
        timeoutMs: 60000,
        allowedTypes: [".pdf", ".docx", ".xlsx", ".csv", ".txt", ".xml", ".json", ".zip", ".tar", ".gz"],
    };

    app.listen(PORT, () => {
        console.log("Meridian worker running on port %d", PORT);
    });
}

start().catch(console.error);
