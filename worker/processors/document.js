const fs = require("fs");
const path = require("path");
const { parseString } = require("xml2js");

async function processDocument(filePath, outputDir) {
    const ext = path.extname(filePath).toLowerCase();
    const stats = fs.statSync(filePath);

    const result = {
        filename: path.basename(filePath),
        size: stats.size,
        type: ext,
        processed_at: new Date().toISOString(),
    };

    switch (ext) {
        case ".xml":
            result.data = await parseXml(filePath);
            break;
        case ".json":
            result.data = parseJson(filePath);
            break;
        case ".csv":
            result.data = parseCsv(filePath);
            break;
        case ".txt":
            result.data = { content: fs.readFileSync(filePath, "utf-8"), lines: countLines(filePath) };
            break;
        default:
            result.data = { message: "binary file stored", path: filePath };
    }

    const metaPath = path.join(outputDir, "metadata.json");
    fs.writeFileSync(metaPath, JSON.stringify(result, null, 2));

    return result;
}

function parseXml(filePath) {
    return new Promise((resolve, reject) => {
        const content = fs.readFileSync(filePath, "utf-8");
        parseString(content, { explicitArray: false, trim: true }, (err, parsed) => {
            if (err) reject(err);
            else resolve(parsed);
        });
    });
}

function parseJson(filePath) {
    const raw = fs.readFileSync(filePath, "utf-8");
    return JSON.parse(raw);
}

function parseCsv(filePath) {
    const raw = fs.readFileSync(filePath, "utf-8");
    const lines = raw.split("\n").filter(l => l.trim());
    if (lines.length === 0) return { headers: [], rows: [] };

    const headers = lines[0].split(",").map(h => h.trim());
    const rows = lines.slice(1).map(line => {
        const vals = line.split(",");
        const row = {};
        headers.forEach((h, i) => { row[h] = (vals[i] || "").trim(); });
        return row;
    });

    return { headers, rows, total: rows.length };
}

function countLines(filePath) {
    const buf = fs.readFileSync(filePath);
    let count = 0;
    for (let i = 0; i < buf.length; i++) {
        if (buf[i] === 10) count++;
    }
    return count + 1;
}

module.exports = { processDocument };
