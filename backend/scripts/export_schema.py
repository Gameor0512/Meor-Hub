"""Exporta el JSON Schema del modelo nativo para generar los tipos del frontend.

Uso (desde backend/): python scripts/export_schema.py ../frontend/src/model/document.schema.json
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.document import PresentationDocument  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "document.schema.json")
schema = PresentationDocument.model_json_schema(mode="serialization")
schema["title"] = "PresentationDocument"
out.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Esquema escrito en {out}")
