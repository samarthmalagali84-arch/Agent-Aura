"""Generate a small 3D model from a natural-language description.

The result is a self-contained Wavefront OBJ file, so this feature works
without Blender or another 3D application being installed.
"""
from __future__ import annotations

import re
from pathlib import Path

from core import gemini


_MAX_MODEL_CHARS = 120_000
_MAX_VERTICES = 500
_MAX_FACES = 1000
_SAFE_NAME = re.compile(r"[^a-zA-Z0-9_-]+")
_FLOAT = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"


def _model_directory() -> Path:
    directory = Path.home() / "Desktop" / "AURA_3D_Models"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _safe_stem(name: str, description: str) -> str:
    value = (name or description or "model").strip()
    value = _SAFE_NAME.sub("_", value).strip("_")
    return (value or "model")[:80]


def _extract_obj(text: str) -> str:
    """Extract OBJ text from a model response and reject non-OBJ commentary."""
    candidate = text.strip()
    fenced = re.search(r"```(?:obj|wavefront)?\s*(.*?)```", candidate, re.IGNORECASE | re.DOTALL)
    if fenced:
        candidate = fenced.group(1).strip()

    lines = []
    for line in candidate.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(("#", "o ", "g ", "s ", "usemtl ", "mtllib ",
                                "v ", "vn ", "vt ", "f ")):
            lines.append(stripped)

    vertex_lines = [line for line in lines if line.startswith("v ")]
    face_lines = [line for line in lines if line.startswith("f ")]
    if len(vertex_lines) < 3 or not face_lines:
        raise ValueError("The AI response did not contain a valid OBJ mesh.")
    if len(vertex_lines) > _MAX_VERTICES or len(face_lines) > _MAX_FACES:
        raise ValueError("The generated mesh exceeded the polygon limit.")

    vertex_pattern = re.compile(rf"^v\s+{_FLOAT}\s+{_FLOAT}\s+{_FLOAT}(?:\s+.*)?$")
    if any(not vertex_pattern.match(line) for line in vertex_lines):
        raise ValueError("The generated mesh contains an invalid vertex.")

    for face in face_lines:
        references = face.split()[1:]
        if len(references) not in (3, 4):
            raise ValueError("The generated mesh contains a non-triangle or non-quad face.")
        for reference in references:
            vertex_index = reference.split("/", 1)[0]
            if not vertex_index.isdigit() or not 0 < int(vertex_index) <= len(vertex_lines):
                raise ValueError("The generated mesh contains an invalid face reference.")
    return "\n".join(lines) + "\n"


def _generate_obj(description: str) -> str:
    prompt = f"""Create a low-poly Wavefront OBJ mesh for: {description}

Return ONLY the OBJ file contents. Do not use markdown fences or explanations.
Requirements:
- Include an object name with an `o` line.
- Use at most 500 vertex lines and 1000 face lines.
- Use only ASCII OBJ directives: o, g, v, vt, vn, f, s, and comments.
- Faces must reference existing vertices and use triangles or quads.
- Make the object recognizable, closed where practical, and centered near the origin.
"""
    response = gemini.call(prompt, tier=gemini.SMART, timeout_ms=90000)
    if response is None or not getattr(response, "text", "").strip():
        raise RuntimeError("The AI model did not return a 3D mesh.")
    text = response.text.strip()
    if len(text) > _MAX_MODEL_CHARS:
        raise ValueError("The generated mesh exceeded the safe size limit.")
    return _extract_obj(text)


def generate_3d_model(parameters: dict, player=None, speak=None) -> str:
    """Generate and save an OBJ model described by the user."""
    params = parameters or {}
    description = str(params.get("description") or params.get("prompt") or "").strip()
    if not description:
        return "Please describe the 3D model to generate."
    if len(description) > 1000:
        return "The 3D model description is too long; keep it under 1000 characters."

    try:
        obj = _generate_obj(description)
        output = _model_directory() / f"{_safe_stem(params.get('name', ''), description)}.obj"
        if output.exists():
            index = 2
            while True:
                candidate = output.with_name(f"{output.stem}_{index}{output.suffix}")
                if not candidate.exists():
                    output = candidate
                    break
                index += 1
        output.write_text(obj, encoding="ascii")
        return f"3D model generated successfully. OBJ file saved to: {output}"
    except Exception as exc:
        return f"3D model generation failed: {exc}"


TOOL = {
    "name": "generate_3d_model",
    "description": (
        "Generates a 3D model from a natural-language description and saves it "
        "as a Wavefront OBJ file in Desktop/AURA_3D_Models. Use this whenever "
        "the user asks to generate, create, or make a 3D model, object, character, "
        "vehicle, building, or prop. Do not claim it was generated unless this "
        "tool returns a successful saved path."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "description": {
                "type": "STRING",
                "description": "What the 3D model should depict, including useful style or detail.",
            },
            "name": {
                "type": "STRING",
                "description": "Optional filename stem, without an extension.",
            },
        },
        "required": ["description"],
    },
    "handler": generate_3d_model,
}
