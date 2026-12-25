from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from PIL.Image import DecompressionBombError

from ..errors import NotFoundError, ValidationError
from ..models.product import Product
from ..repositories.category_repository import CategoryRepository
from ..repositories.product_repository import ProductRepository

_ALLOWED_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
_MAX_IMAGE_DIMENSION = 800


class ProductService:
    """Product management including local image storage.

    Images are copied into the managed ``product_images`` directory and only
    the *file name* is stored in the database, so the data folder stays
    portable and independent from the installation directory.
    """

    def __init__(
        self,
        products: ProductRepository,
        categories: CategoryRepository,
        images_dir: Path,
    ) -> None:
        self._products = products
        self._categories = categories
        self._images_dir = Path(images_dir)
        self._images_dir.mkdir(parents=True, exist_ok=True)

    # -- queries (thin pass-through) -------------------------------------------

    def list_products(self, **filters) -> list[Product]:
        return self._products.list_products(**filters)

    def get_product(self, product_id: int) -> Product:
        return self._products.get(product_id)

    def resolve_image_path(self, product: Product | None) -> Path | None:
        if product is None or not product.image_path:
            return None
        candidate = self._images_dir / product.image_path
        return candidate if candidate.is_file() else None

    # -- commands -------------------------------------------------------------

    def save_product(
        self,
        *,
        product_id: int | None = None,
        name: str,
        price: int,
        category_id: int,
        is_active: bool = True,
        image_source: Path | None = None,
        remove_image: bool = False,
    ) -> Product:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValidationError("نام محصول نمی‌تواند خالی باشد.")
        try:
            price = int(price)
        except (TypeError, ValueError) as exc:
            raise ValidationError("قیمت باید یک عدد صحیح (به ریال) باشد.") from exc
        if price < 0:
            raise ValidationError("قیمت نمی‌تواند منفی باشد.")
        self._categories.get(category_id)  # raises NotFoundError with a Persian message

        if product_id is None:
            new_image = self._store_image(image_source) if image_source else None
            return self._products.create(
                name=clean_name,
                price=price,
                category_id=category_id,
                image_path=new_image,
                is_active=is_active,
            )

        current = self._products.get(product_id)
        fields: dict = {"name": clean_name, "price": price, "category_id": category_id, "is_active": is_active}
        if remove_image:
            fields["image_path"] = None
        elif image_source is not None:
            fields["image_path"] = self._store_image(image_source)
        try:
            updated = self._products.update_fields(product_id, fields)
        except BaseException:
            # a staged image file whose row never landed is an orphan — remove
            # it so a failed edit leaves neither a broken row nor junk files
            staged = fields.get("image_path")
            if staged:
                try:
                    (self._images_dir / staged).unlink()
                except OSError:
                    pass
            raise
        # The database row is committed first; only afterwards is the old
        # image file removed. A failed update must never leave the row
        # pointing at a file that no longer exists (previous image lost).
        if remove_image:
            self._delete_image_file(current.image_path)
        elif image_source is not None and current.image_path != updated.image_path:
            self._delete_image_file(current.image_path)
        return updated

    def delete_product(self, product_id: int) -> None:
        """Soft delete: the row (and thus old order snapshots) stay intact."""
        self._products.soft_delete(product_id)

    def restore_product(self, product_id: int) -> None:
        self._products.restore(product_id)

    def set_active(self, product_id: int, active: bool) -> None:
        self._products.set_active(product_id, active)

    def move(self, product_id: int, direction: int) -> None:
        self._products.move(product_id, direction)

    def reorder(self, ordered_ids: list[int]) -> None:
        self._products.reorder(ordered_ids)

    # -- image helpers -----------------------------------------------------------

    def _store_image(self, source: Path | None) -> str:
        if source is None or not Path(source).is_file():
            raise ValidationError("فایل تصویر یافت نشد.")
        source = Path(source)
        if source.suffix.lower() not in _ALLOWED_SUFFIXES:
            raise ValidationError("فرمت تصویر پشتیبانی نمی‌شود (png، jpg، bmp، webp).")
        try:
            image = Image.open(source)
            image.load()
        except DecompressionBombError as exc:
            raise ValidationError("تصویر بسیار بزرگ است؛ یک تصویر کوچک‌تر انتخاب کنید.") from exc
        except (UnidentifiedImageError, OSError) as exc:
            raise ValidationError("فایل انتخاب‌شده یک تصویر معتبر نیست.") from exc

        dest_name = f"{uuid.uuid4().hex}{source.suffix.lower()}"
        dest = self._images_dir / dest_name
        try:
            if max(image.size) > _MAX_IMAGE_DIMENSION:
                # Downscaled copies are re-encoded as JPEG: the stored extension
                # must match the real content format, so force a .jpg name.
                dest_name = f"{uuid.uuid4().hex}.jpg"
                dest = self._images_dir / dest_name
                scale = Image.new("RGB", image.size, (255, 255, 255))
                if image.mode in ("RGBA", "LA", "P"):
                    rgba = image.convert("RGBA")
                    scale.paste(rgba, mask=rgba.split()[-1])  # white background, no black halo
                else:
                    scale.paste(image.convert("RGB"))
                scale.thumbnail((_MAX_IMAGE_DIMENSION, _MAX_IMAGE_DIMENSION), Image.LANCZOS)
                scale.save(dest, format="JPEG", quality=88)
            else:
                shutil.copyfile(source, dest)
        except OSError as exc:
            # On Windows the picked file is often still held open (photo
            # viewer, Explorer thumbnails, OneDrive) — that must surface as
            # a readable message, not a silent dead save button.
            raise ValidationError(
                "ذخیره تصویر ممکن نشد؛ فایل احتمالاً در برنامه دیگری باز است یا اجازهٔ دسترسی ندارد."
            ) from exc
        return dest_name

    def _delete_image_file(self, rel_name: str | None) -> None:
        if not rel_name:
            return
        candidate = self._images_dir / rel_name
        if candidate.is_file() and self._images_dir in candidate.resolve().parents:
            try:
                candidate.unlink()
            except OSError:
                pass  # an orphaned image file is not worth failing the request
