const fs = require("fs");
const path = require("path");
const unzipper = require("unzipper");
const { processDocument } = require("./document");

async function processArchive(archivePath, outputDir) {
    const ext = path.extname(archivePath).toLowerCase();
    const extractDir = path.join(outputDir, "extracted");
    fs.mkdirSync(extractDir, { recursive: true });

    if (ext === ".zip") {
        await extractZip(archivePath, extractDir);
    } else {
        return { error: "only zip archives supported currently" };
    }

    const files = walkDir(extractDir);
    const results = [];

    for (const file of files) {
        try {
            const r = await processDocument(file, outputDir);
            results.push(r);
        } catch (err) {
            results.push({ filename: path.basename(file), error: err.message });
        }
    }

    return {
        archive: path.basename(archivePath),
        extracted: files.length,
        results: results,
    };
}

async function extractZip(zipPath, destDir) {
    const directory = await unzipper.Open.file(zipPath);
    for (const entry of directory.files) {
        const fullPath = path.join(destDir, entry.path);

        if (entry.type === "Directory") {
            fs.mkdirSync(fullPath, { recursive: true });
            continue;
        }

        fs.mkdirSync(path.dirname(fullPath), { recursive: true });
        const content = await entry.buffer();
        fs.writeFileSync(fullPath, content);
    }
}

function walkDir(dir) {
    let results = [];
    const entries = fs.readdirSync(dir, { withFileTypes: true });
    for (const entry of entries) {
        const fullPath = path.join(dir, entry.name);
        if (entry.isDirectory()) {
            results = results.concat(walkDir(fullPath));
        } else {
            results.push(fullPath);
        }
    }
    return results;
}

module.exports = { processArchive };
