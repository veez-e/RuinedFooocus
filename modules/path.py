from pathlib import Path
import hashlib
import json
import os
try:
    # This can fail during the first run
    import requests
    from tqdm import tqdm
except:
    pass


class PathManager:
    DEFAULT_PATHS = {
        "path_checkpoints": ["../models/checkpoints/"],
        "path_diffusers": "../models/diffusers/",
        "path_diffusers_cache": "../models/diffusers_cache/",
        "path_downloads": "../models/downloads/",
        "path_loras": ["../models/loras/"],
        "path_controlnet": "../models/controlnet/",
        "path_vae_approx": "../models/vae_approx/",
        "path_vae": "../models/vae/",
        "path_preview": "../outputs/preview.jpg",
        "path_faceswap": "../models/faceswap/",
        "path_insightface": "../models/insightface/",
        "path_upscalers": "../models/upscale_models",
        "path_outputs": "../outputs/",
        "path_clip": "../models/clip/",
        "path_clip_vision": "../models/clip_vision/",
        "path_cache": "../cache/",
        "path_llm": "../models/llm",
        "path_inbox": "../models/inbox",
        "path_presets": "presets",
    }

    EXTENSIONS = [".pth", ".ckpt", ".bin", ".safetensors", ".gguf", ".merge"]

    # Add a dictionary to store file download information
    DOWNLOADABLE_FILES = {}

    name = None
    settings_path = None
    paths = None

    def __init__(self):
        from argparser import args
        # Verified promoted files are immutable to the normal runtime identity.
        # Keep their hashes only in memory so repeated pipeline loads do not
        # re-read tens of gigabytes during one application session.
        self._verified_integrity_cache = set()
        self.name = args.settings
        self.set_settings_path(args.settings)
        self.paths = self.load_paths()
        self.model_paths = self.get_model_paths()
        self.upscaler_filenames = self.get_model_filenames(
            self.model_paths["upscaler_path"]
        )

        pathdb_folder = "modules/pathdb"
        files = os.listdir(pathdb_folder)
        for file in files:
            # Check if the file has a .json extension
            if file.endswith('.json'):
                file_path = os.path.join(pathdb_folder, file)

                try:
                    # Open and read the JSON file
                    with open(file_path, 'r') as json_file:
                        data = json.load(json_file)
                        self.DOWNLOADABLE_FILES.update(data)
                except Exception as e:
                    print(f"Error reading {file}: {e}")

    def set_settings_path(self, subfolder=None):
        self.subfolder = subfolder
        if self.subfolder in [None, "", "default"]:
            path = Path("settings/paths.json")
        else:
            path = Path(f"settings/{self.subfolder}/paths.json")
        if not path.parent.exists():
            path.parent.mkdir()
        self.settings_path = path

    def load_paths(self):
        paths = self.DEFAULT_PATHS.copy()
        if self.settings_path.exists():
            with self.settings_path.open() as f:
                paths.update(json.load(f))
        for key in self.DEFAULT_PATHS:
            if key not in paths:
                paths[key] = self.DEFAULT_PATHS[key]
        # Fix paths
        for key in ['path_checkpoints', 'path_loras']:
            if key in paths and not isinstance(paths[key], list): # Some folders should be lists
                paths[key] = [paths[key]]

        with self.settings_path.open("w") as f:
            json.dump(paths, f, indent=2)
        return paths

    def save_paths(self):
        paths = self.paths

#        for key in newpaths:
#            if key not in paths:
#                paths[key] = newpaths[key]
        with self.settings_path.open("w") as f:
            json.dump(paths, f, indent=2)
        return paths

    def get_model_paths(self):
        return {
            "modelfile_path": self.get_abspath_folder(self.paths["path_checkpoints"]),
            "diffusers_path": self.get_abspath_folder(self.paths["path_diffusers"]),
            "diffusers_cache_path": self.get_abspath_folder(
                self.paths["path_diffusers_cache"]
            ),
            "download_path": self.get_abspath_folder(self.paths["path_downloads"]),
            "lorafile_path": self.get_abspath_folder(self.paths["path_loras"]),
            "controlnet_path": self.get_abspath_folder(self.paths["path_controlnet"]),
            "vae_approx_path": self.get_abspath_folder(self.paths["path_vae_approx"]),
            "vae_path": self.get_abspath_folder(self.paths["path_vae"]),
            "temp_outputs_path": self.get_abspath_folder(self.paths["path_outputs"]),
            "temp_preview_path": self.get_abspath(self.paths["path_preview"]),
            "faceswap_path": self.get_abspath_folder(self.paths["path_faceswap"]),
            # Provisioned separately because the Buffalo_l model license is
            # distinct from the application. The runtime must not create or
            # populate this approved-model location.
            "insightface_path": self.get_abspath(self.paths["path_insightface"]),
            "upscaler_path": self.get_abspath_folder(self.paths["path_upscalers"]),
            "clip_path": self.get_abspath_folder(self.paths["path_clip"]),
            "clip_vision_path": self.get_abspath_folder(self.paths["path_clip_vision"]),
            "cache_path": self.get_abspath_folder(self.paths["path_cache"]),
            "llm_path": self.get_abspath_folder(self.paths["path_llm"]),
            "inbox_path": self.get_abspath_folder(self.paths["path_inbox"]),
            "preset_path": self.get_abspath_folder(self.paths["path_presets"]),
        }

    def get_abspath_folder(self, path):
        if isinstance(path, list):
            rc = []
            for folder in path:
                rc.append(self.get_abspath(folder))
        else:
            rc = self.get_abspath(path)
            if not rc.exists():
                rc.mkdir(parents=True, exist_ok=True)
        return rc

    def get_abspath(self, path):
        return Path(path) if Path(path).is_absolute() else Path(__file__).parent / path

    def get_model_filenames(self, folder_path, cache=None, isLora=False):
        folder_path = Path(folder_path)
        if not folder_path.is_dir():
            raise ValueError(f"{folder_path} is not a valid directory.")
        filenames = []
        for path in folder_path.rglob("*"):
            if path.suffix.lower() in self.EXTENSIONS:
                if isLora:
                    txtcheck = path.with_suffix(".txt")
                    if txtcheck.exists():
                        fstats = txtcheck.stat()
                        if fstats.st_size > 0:
                            path = path.with_suffix(f"{path.suffix}")
                filenames.append(str(path.relative_to(folder_path)))
        # Return a sorted list, prepend names with 0 if they are in a folder or 1
        # if it is a plain file. This will sort folders above files in the dropdown
        return sorted(
            filenames,
            key=lambda x: (
                f"0{x.casefold()}"
                if not str(Path(x).parent) == "."
                else f"1{x.casefold()}"
            ),
        )

    def get_presets(self):
        folder_path = Path(self.paths['path_presets'])
        if not folder_path.is_dir():
            raise ValueError(f"{folder_path} is not a valid directory.")
        filenames = []
        for path in folder_path.rglob("*.png"):
            filenames.append(path)
        # Return a sorted list, prepend names with 0 if they are in a folder or 1
        presets = sorted(
            filenames,
            key=lambda x: (
                f"0{str(x).casefold()}"
                if not str(x.parent) == "."
                else f"1{str(x).casefold()}"
            ),
        )
        return map(
            lambda x: (x, str(Path(x).with_suffix('').name)), presets
        )


    def get_diffusers_filenames(self, folder_path, cache=None, isLora=False):
        folder_path = Path(folder_path)
        if not folder_path.is_dir():
            raise ValueError(f"{folder_path} is not a valid directory.")
        filenames = []
        for path in folder_path.glob("*/*"):
            filenames.append(f"🤗:{path.relative_to(folder_path)}")
        return sorted(
            filenames,
            key=lambda x: (
                f"0{x.casefold()}"
                if not str(Path(x).parent) == "."
                else f"1{x.casefold()}"
            ),
        )

    def get_file_path(self, file_key, default=None):
        """
        Get the path for a file, downloading it if it doesn't exist.
        """
        if file_key not in self.DOWNLOADABLE_FILES:
            return default

        file_info = self.DOWNLOADABLE_FILES[file_key]
        expected_integrity = self._get_expected_integrity(file_info)
        requires_promotion = file_info.get("requires_promotion", False)
        if not isinstance(requires_promotion, bool):
            raise ValueError(
                f"Model record {file_key!r} has a non-boolean requires_promotion value."
            )
        if requires_promotion and expected_integrity is None:
            raise ValueError(
                f"Promotion-required model record {file_key!r} must include "
                "both bytes and sha256."
            )

        integrity_failures = []
        for file_path in self._get_file_candidates(
            file_info,
            include_download=not requires_promotion,
        ):
            if not file_path.exists():
                continue

            if expected_integrity is None:
                # Preserve the historic behavior for legacy, unpinned records.
                return file_path

            try:
                self._verify_file_integrity(
                    file_path,
                    expected_integrity,
                    cache_result=requires_promotion,
                )
            except (OSError, ValueError) as exc:
                integrity_failures.append(f"{file_path}: {exc}")
                continue
            return file_path

        if requires_promotion:
            if integrity_failures:
                raise ValueError(
                    f"No verified promoted copy of {file_info['filename']} is available. "
                    + " ".join(integrity_failures)
                )
            raise FileNotFoundError(
                f"Required promoted model {file_info['filename']} was not found in "
                "the configured discovery roots. Stage, verify, and promote it "
                "before starting RuinedFooocus."
            )

        for failure in integrity_failures:
            print(f"Ignoring model candidate that failed integrity verification: {failure}")

        return self.download_file(file_key)

    def get_folder_file_path(self, folder, filename, default=None):
        return self.get_file_path(f"{str(folder)}/{str(filename)}", default=default)

    def get_folder_list(self, folder):
        result = []
        for file in self.DOWNLOADABLE_FILES:
            if file.startswith(f"{folder}/"):
                result.append(self.DOWNLOADABLE_FILES[file]["filename"])
        # FIXME: also list files already in folder
        return result


    def download_file(self, file_key):
        """
        Download a file into the dedicated writable download root.

        Model discovery roots may be read-only (for example, a protected model
        vault). Downloads must never use one of those roots as their target.
        """
        file_info = self.DOWNLOADABLE_FILES[file_key]
        if file_info.get("requires_promotion"):
            raise RuntimeError(
                f"{file_info['filename']} requires verified promotion and cannot be "
                "downloaded into writable runtime staging."
            )
        file_path = self._get_download_file_path(file_info)
        file_path.parent.mkdir(parents=True, exist_ok=True)

        token = os.environ.get("HF_TOKEN")
        headers = {"Authorization": f"Bearer {token}"} if token else None
        temp_path = file_path.with_name(f"{file_path.name}.{os.getpid()}.partial")

        print(f"Downloading {file_info['url']}...")
        digest = hashlib.sha256()
        downloaded = 0
        try:
            with requests.get(
                file_info["url"],
                stream=True,
                headers=headers,
                timeout=(15, 300),
            ) as response:
                response.raise_for_status()
                total_size = int(response.headers.get("content-length", 0))
                with open(temp_path, "wb") as file, tqdm(
                    desc=file_info["filename"],
                    total=total_size,
                    unit="iB",
                    unit_scale=True,
                    unit_divisor=1024,
                ) as progress_bar:
                    for data in response.iter_content(chunk_size=1024 * 1024):
                        if not data:
                            continue
                        size = file.write(data)
                        digest.update(data)
                        downloaded += size
                        progress_bar.update(size)

            expected_size = file_info.get("bytes")
            if expected_size is not None and downloaded != int(expected_size):
                raise ValueError(
                    f"Downloaded size mismatch for {file_info['filename']}: "
                    f"expected {expected_size}, got {downloaded}."
                )

            expected_hash = file_info.get("sha256")
            actual_hash = digest.hexdigest()
            if expected_hash and actual_hash.casefold() != str(expected_hash).casefold():
                raise ValueError(
                    f"Downloaded SHA-256 mismatch for {file_info['filename']}: "
                    f"expected {expected_hash}, got {actual_hash}."
                )

            os.replace(temp_path, file_path)
        except Exception:
            if temp_path.exists():
                temp_path.unlink()
            raise

        print(f"Downloaded {file_info['filename']} to {file_path}")
        return file_path

    def _get_expected_integrity(self, file_info):
        expected_size = file_info.get("bytes")
        expected_hash = file_info.get("sha256")
        has_size = expected_size is not None
        has_hash = expected_hash not in (None, "")

        if not has_size and not has_hash:
            return None
        if not has_size or not has_hash:
            raise ValueError(
                f"Pinned model record {file_info.get('filename', '<unknown>')!r} must "
                "include both bytes and sha256."
            )

        try:
            expected_size = int(expected_size)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid byte count for {file_info.get('filename', '<unknown>')!r}."
            ) from exc
        if expected_size < 0:
            raise ValueError(
                f"Invalid byte count for {file_info.get('filename', '<unknown>')!r}."
            )

        expected_hash = str(expected_hash).casefold()
        if len(expected_hash) != 64 or any(
            character not in "0123456789abcdef" for character in expected_hash
        ):
            raise ValueError(
                f"Invalid SHA-256 for {file_info.get('filename', '<unknown>')!r}."
            )

        return expected_size, expected_hash

    def _verify_file_integrity(self, file_path, expected_integrity, cache_result=False):
        expected_size, expected_hash = expected_integrity
        file_path = Path(file_path)
        before = file_path.stat()
        if before.st_size != expected_size:
            raise ValueError(
                f"size mismatch; expected {expected_size}, got {before.st_size}"
            )

        signature = self._integrity_signature(file_path, before, expected_integrity)
        cache = getattr(self, "_verified_integrity_cache", None)
        if cache is None:
            cache = set()
            self._verified_integrity_cache = cache
        if cache_result and signature in cache:
            return

        digest = hashlib.sha256()
        with file_path.open("rb") as stream:
            while True:
                chunk = stream.read(8 * 1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)

        after = file_path.stat()
        after_signature = self._integrity_signature(
            file_path,
            after,
            expected_integrity,
        )
        if after_signature != signature:
            raise ValueError("file changed while its integrity was being verified")

        actual_hash = digest.hexdigest().casefold()
        if actual_hash != expected_hash:
            raise ValueError(
                f"SHA-256 mismatch; expected {expected_hash}, got {actual_hash}"
            )

        if cache_result:
            # Promotion-required candidates never include the writable download
            # root. Their promotion contract makes them immutable to the normal
            # runtime identity, so an in-process stat-bound cache is safe.
            cache.add(signature)

    def _integrity_signature(self, file_path, file_stat, expected_integrity):
        resolved_path = os.path.normcase(str(file_path.resolve()))
        return (
            resolved_path,
            expected_integrity,
            getattr(file_stat, "st_dev", None),
            getattr(file_stat, "st_ino", None),
            file_stat.st_size,
            getattr(file_stat, "st_mtime_ns", None),
            getattr(file_stat, "st_ctime_ns", None),
        )

    def _get_file_candidates(self, file_info, include_download=True):
        folders = self.paths[file_info["path"]]
        if not isinstance(folders, list):
            folders = [folders]
        candidates = [
            self.get_abspath(folder) / file_info["filename"]
            for folder in folders
        ]
        if include_download:
            candidates.append(self._get_download_file_path(file_info))
        return candidates

    def _get_download_file_path(self, file_info):
        download_root = self.get_abspath(self.paths["path_downloads"])
        discovery_folders = self.paths[file_info["path"]]
        if not isinstance(discovery_folders, list):
            discovery_folders = [discovery_folders]

        resolved_download_root = download_root.resolve()
        for folder in discovery_folders:
            resolved_discovery = self.get_abspath(folder).resolve()
            try:
                common = Path(os.path.commonpath([resolved_download_root, resolved_discovery]))
            except ValueError:
                continue
            if common in (resolved_discovery, resolved_download_root):
                raise ValueError(
                    "path_downloads must be separate from all model discovery roots; "
                    f"refusing to download into {download_root}."
                )

        subfolder = file_info.get("download_subdir")
        if not subfolder:
            subfolder = str(file_info["path"]).removeprefix("path_")
        return download_root / subfolder / file_info["filename"]

    def find_lcm_lora(self):
        return self.get_file_path("lcm_lora")
