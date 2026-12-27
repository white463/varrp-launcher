# -*- coding: utf-8 -*-
"""Проверка и загрузка файлов игры (без интерфейса)."""
import hashlib, json, os, socket, urllib.error, urllib.parse, urllib.request


class UpdateError(Exception):
    pass


def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_manifest(base_url):
    try:
        with urllib.request.urlopen(base_url + "/version.json", timeout=10) as r:
            data = json.loads(r.read().decode("utf-8-sig"))
        files = {}
        for rel, info in data["files"].items():
            if not isinstance(info, dict):          # старый формат: только размер
                info = {"size": info}
            files[rel] = (int(info["size"]), info.get("md5"))
        return files
    except urllib.error.HTTPError as e:
        raise UpdateError("Сервер ответил ошибкой %s. Проверьте, что version.json лежит на сервере." % e.code)
    except (urllib.error.URLError, socket.timeout, ConnectionError):
        raise UpdateError("Нет связи с сервером обновлений.\nПроверьте интернет и что сервер запущен.")
    except (ValueError, KeyError, TypeError, AttributeError):
        raise UpdateError("Файл version.json на сервере повреждён.")


def safe_path(root, rel):
    root = os.path.abspath(root)
    target = os.path.abspath(os.path.join(root, rel.replace("\\", "/").lstrip("/")))
    if not target.startswith(root + os.sep):
        raise UpdateError("Недопустимый путь в version.json: %s" % rel)
    return target


def is_current(path, size, md5):
    if not os.path.isfile(path) or os.path.getsize(path) != size:
        return False
    return md5 is None or file_md5(path) == md5


def update(base_url, game_dir, progress):
    """progress(доля 0..1, имя файла). Возвращает число скачанных файлов."""
    files = fetch_manifest(base_url)
    os.makedirs(game_dir, exist_ok=True)
    total = max(sum(s for s, _ in files.values()), 1)
    done = downloaded = 0
    for rel, (size, md5) in files.items():
        target = safe_path(game_dir, rel)
        progress(done / total, rel)
        if not is_current(target, size, md5):
            part = target + ".part"
            try:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                url = base_url + "/" + urllib.parse.quote(rel.replace("\\", "/").lstrip("/"))
                got, last = 0, -1
                with urllib.request.urlopen(url, timeout=30) as r, open(part, "wb") as f:
                    for chunk in iter(lambda: r.read(65536), b""):
                        f.write(chunk)
                        got += len(chunk)
                        percent = int((done + got) * 100 / total)
                        if percent != last:         # не заваливаем интерфейс событиями
                            last = percent
                            progress(min((done + got) / total, 1.0), rel)
                if not is_current(part, size, md5):
                    raise UpdateError("Файл %s скачался не полностью или не совпадает с version.json." % rel)
                os.replace(part, target)
                downloaded += 1
            except (OSError, urllib.error.URLError) as e:
                raise UpdateError("Не удалось скачать %s: %s" % (rel, e))
            finally:
                if os.path.exists(part):
                    os.remove(part)
        done += size
    progress(1.0, "")
    return downloaded
