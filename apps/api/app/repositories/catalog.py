from sqlalchemy import and_, or_, select

from app.core.models import Medicine
from app.repositories.tenant import TenantRepository


class CatalogRepository(TenantRepository):
    def get_medicine(self, medicine_id: str) -> Medicine | None:
        statement = select(Medicine).where(Medicine.id == medicine_id)
        return self.db.scalar(self.scoped(statement, Medicine))

    def get_medicine_by_barcode(self, barcode: str) -> Medicine | None:
        statement = select(Medicine).where(Medicine.barcode == barcode)
        return self.db.scalar(self.scoped(statement, Medicine))

    def create_medicine(
        self,
        *,
        brand_name: str,
        generic_id: str | None = None,
        manufacturer_id: str | None = None,
        dosage_form_id: str | None = None,
        pack_size: str = "10s",
        barcode: str | None = None,
        unit_price: float = 0.0,
        mrp: float = 0.0,
    ) -> Medicine:
        medicine = Medicine(
            tenant_id=self.tenant_id,
            brand_name=brand_name,
            generic_id=generic_id,
            manufacturer_id=manufacturer_id,
            dosage_form_id=dosage_form_id,
            pack_size=pack_size,
            barcode=barcode,
            unit_price=unit_price,
            mrp=mrp,
        )
        self.db.add(medicine)
        self.db.flush()
        return medicine

    def list_medicines(
        self,
        *,
        q: str | None = None,
        barcode: str | None = None,
        cursor_brand_name: str | None = None,
        cursor_id: str | None = None,
        limit: int = 50,
    ) -> list[Medicine]:
        statement = (
            self.scoped(select(Medicine), Medicine)
            .order_by(Medicine.brand_name, Medicine.id)
            .limit(limit)
        )

        if barcode:
            statement = statement.where(Medicine.barcode == barcode)
        elif q:
            pattern = f"%{q}%"
            statement = statement.where(
                or_(
                    Medicine.brand_name.ilike(pattern),
                    Medicine.barcode.ilike(pattern),
                )
            )

        if cursor_brand_name is not None and cursor_id is not None:
            statement = statement.where(
                or_(
                    Medicine.brand_name > cursor_brand_name,
                    and_(Medicine.brand_name == cursor_brand_name, Medicine.id > cursor_id),
                )
            )

        return list(self.db.scalars(statement).all())
