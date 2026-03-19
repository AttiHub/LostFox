import os
import hashlib
import mimetypes
from config.settings import UPLOAD_FOLDER, ALLOWED_EXTENSIONS


def allowed_file(filename):
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def save_upload(file_obj, subfolder="general"):
    if not file_obj or not file_obj.filename:
        return None, "no file provided"

    if not allowed_file(file_obj.filename):
        return None, "file type not allowed"

    target_dir = os.path.join(UPLOAD_FOLDER, subfolder)
    os.makedirs(target_dir, exist_ok=True)

    filename = file_obj.filename
    filepath = os.path.join(target_dir, filename)

    file_obj.save(filepath)

    file_hash = _hash_file(filepath)

    return {
        "path": filepath,
        "filename": filename,
        "size": os.path.getsize(filepath),
        "hash": file_hash,
        "mime": mimetypes.guess_type(filename)[0],
    }, None


def get_upload(subfolder, filename):
    filepath = os.path.join(UPLOAD_FOLDER, subfolder, filename)
    if not os.path.isfile(filepath):
        return None
    return filepath


def delete_upload(subfolder, filename):
    filepath = os.path.join(UPLOAD_FOLDER, subfolder, filename)
    if os.path.isfile(filepath):
        os.remove(filepath)
        return True
    return False


def _hash_file(filepath, algo="sha256"):
    h = hashlib.new(algo)
    with open(filepath, "rb") as f:
        while True:
            chunk = f.read(8192)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def read_file_contents(base_dir, relative_path):
    full_path = os.path.join(base_dir, relative_path)
    with open(full_path, "r") as f:
        return f.read()
