from pprint import pprint

from data_pipeline.preprocessing.data_fusion import (
    fuse_records
)

records = [
    {
        "provider": "kakao_map",
        "source_place_id": "K001",
        "source_name": "가상찻집",
        "source_address": "서울 종로구 가상길 10",
        "source_phone": "02-0000-0000",
        "source_latitude": 37.57,
        "source_longitude": 126.98,
        "source_business_status": "unknown"
    },
    {
        "provider": "google_maps",
        "source_place_id": "G001",
        "source_name": "가상 찻집",
        "source_address": "서울 종로구 가상길 10",
        "source_phone": None,
        "source_latitude": 37.57,
        "source_longitude": 126.98,
        "source_business_status": "operational"
    }
]

results = fuse_records(records)

print("Before fusion:", len(records))
print("After fusion:", len(results))

pprint(results)