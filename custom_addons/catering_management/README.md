# F-11–F-14 mock implementation

This is a temporary UI and calculation scaffold for the Member 5 features. All
orders displayed by this implementation come from `catering.capacity.mock.order`
and are explicitly labelled **MOCK/DEMO**. Do not use customer data here.

## Try the mock flow

1. Install or upgrade `catering_management` from Apps.
2. Assign a test user one of the temporary groups: `Direktur Operasional (Mock)`
   or `Tim Admin (Mock)`.
3. Open **Kapasitas Katering (MOCK) → Ringkasan Operasional (Mock)**.
4. Choose a date with no capacity slots and click **Muat Data Contoh**.
5. Review the three sample time slots, order counts, used/remaining portions,
   warning states, menu recap, and capacity change history.

The sample loader is opt-in and refuses to add samples to a date that already
has capacity records. Sample orders contain draft, confirmed, changed, and
cancelled states. Cancelled orders are excluded from usage. Each order's
`jumlah_porsi_katering` contributes once to capacity; menu component lines are
only used for the menu recap.

## Integration contract for the group

`models/layanan_kapasitas.py` is the only layer that currently reads the mock
order model. Replace `get_active_order_data(capacity_slot)` with a query against
the shared order model when Anggota 2/3 publish it. Preserve this normalized
shape so the capacity and summary UI can stay stable:

```python
[
    {
        "referensi": "ORDER-001",
        "jumlah_porsi": 100,  # one serving per person, counted once
        "detail": [
            {"nama_menu": "Nasi", "jumlah_porsi": 100},
            {"nama_menu": "Ayam", "jumlah_porsi": 100},
        ],
    },
]
```

Include orders in Draf, Terkonfirmasi, and Berubah states; exclude Dibatalkan.
The temporary access groups in `security/capacity_security.xml` must also be
mapped to the real groups created by Anggota 1 before the final integration.

The test in `tests/test_capacity_summary.py` covers F-14 aggregation with mock
records, including cancelled-order exclusion and the distinction between a
catering serving and its menu components.
