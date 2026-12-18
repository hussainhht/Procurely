from itertools import batched
from time import perf_counter

from bson import BSON
from bson.codec_options import CodecOptions
from bson.raw_bson import RawBSONDocument
from pymongo.errors import BulkWriteError

from .db import LINES
from .extract import annotated, metadata
from .transform import transform

BATCH = 2000


def fields(**types):
    properties = {}
    for kind, names in types.items():
        for name in names.split():
            properties[name] = {
                "bsonType": [kind, "null"] if name.endswith("?") else kind
            }
    return {name.rstrip("?"): spec for name, spec in properties.items()}


def obj(props):
    return {"bsonType": "object", "required": list(props), "properties": props}


quality = fields(
    int="exact_duplicate_group_size",
    decimal="arithmetic_diff?",
    bool="has_missing_item_price missing_description is_po_number_corrupted scientific_po is_exact_duplicate_occurrence arithmetic_discrepancy invalid_purchase_date missing_purchase_date missing_supplier malformed_qualification ungeocoded family_corrected malformed_classification classification_mismatch unmapped_commodity possible_truncation",
)
strings = {"bsonType": "array", "items": {"bsonType": "string"}}
schema = obj(
    {
        **fields(
            int="source_row_number creation_year creation_month fiscal_quarter_num",
            string="po_key department_name purchase_order_number requisition_number? lpa_number? creation_year_month fiscal_year fiscal_quarter calendar_quarter purchase_date_raw? acquisition_type acquisition_method sub_acquisition_type? sub_acquisition_method?",
            date="creation_date purchase_date?",
            decimal="quantity? unit_price? total_price?",
            bool="calcard is_contract_spend is_negative_adjustment is_zero_dollar",
        ),
        "purchase_date_status": {
            "enum": ["valid", "missing", "invalid_format", "out_of_range_typo"]
        },
        "supplier": obj(
            {
                **fields(
                    string="code? name? name_normalized? zip_code_raw? zip_code_5?",
                    bool="is_certified is_placeholder",
                    object="location?",
                ),
                "qualifications": strings,
            }
        ),
        "item": obj(fields(string="name? name_normalized? description?")),
        "unspsc": obj(
            {
                **fields(
                    string="normalized_code? commodity_title? class_code? class_title? family_code? family_title? segment_code? segment_title?"
                ),
                "classification_codes": strings,
            }
        ),
        "data_quality": obj(quality),
    }
)
validator = {"$jsonSchema": schema}


def documents():
    for args in annotated():
        try:
            yield transform(*args)
        except ValueError as exc:
            raise ValueError(f"Record {args[0]}: {exc}") from exc


def missing_rows(lines, batch):
    # Compare the exact BSON, including decimal precision and field order.
    bounds = {
        "$gte": batch[0]["source_row_number"],
        "$lte": batch[-1]["source_row_number"],
    }
    raw = lines.with_options(codec_options=CodecOptions(document_class=RawBSONDocument))
    cursor = raw.find({"source_row_number": bounds}, {"_id": 0}).sort(
        "source_row_number"
    )
    pending = []
    with cursor:
        current = next(cursor, None)
        for doc in batch:
            if current is not None and current.raw == BSON.encode(doc):
                current = next(cursor, None)
            else:
                pending.append(doc)
        if current is not None:
            raise RuntimeError(f"Existing data differs in range {bounds}")
    return pending


def load(db):
    started = perf_counter()
    info = metadata()
    manifest = db.imports
    previous = manifest.find_one({"_id": LINES})
    if not previous:
        if LINES in db.list_collection_names():
            raise RuntimeError("Refusing unmanaged collection")
        manifest.insert_one({"_id": LINES, "source": info, "state": "loading"})
    elif previous.get("source") != info:
        raise RuntimeError("Source or schema mismatch")
    if LINES not in db.list_collection_names():
        db.create_collection(LINES, validator=validator)
    lines = db[LINES]
    if lines.options().get("validator") != validator:
        raise RuntimeError("Unexpected validator")
    lines.create_index("source_row_number", unique=True)
    manifest.update_one({"_id": LINES}, {"$set": {"state": "loading"}})
    existing = lines.count_documents({})
    print("Existing rows", existing, flush=True)
    inserted = 0
    for batch in batched(documents(), BATCH):
        pending = missing_rows(lines, batch) if existing else batch
        if pending:
            try:
                lines.insert_many(pending, ordered=True)
            except BulkWriteError as e:
                raise RuntimeError(
                    f"Batch ending at {batch[-1]['source_row_number']} failed, inserted {e.details.get('nInserted')} in batch. Rerun after diagnosis."
                ) from None
            inserted += len(pending)
        n = batch[-1]["source_row_number"]
        if n % 50000 == 0:
            print("Processed", n, flush=True)
    if metadata() != info:
        raise RuntimeError("Source changed during ingestion")
    print(f"Inserted {inserted} in {perf_counter() - started:.1f}s", flush=True)
    return lines
