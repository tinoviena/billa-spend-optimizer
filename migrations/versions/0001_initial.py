from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "receipts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_id", sa.String(length=255), nullable=False),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("store_chain", sa.String(length=32), nullable=False),
        sa.Column("receipt_date", sa.Date(), nullable=True),
        sa.Column("total_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("oes_earned", sa.Integer(), nullable=True),
        sa.Column("oes_redeemed", sa.Integer(), nullable=True),
        sa.Column("rabattsammler_pct", sa.Integer(), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("receipt_level_discounts", sa.JSON(), nullable=False),
        sa.Column("vat_breakdown", sa.JSON(), nullable=False),
        sa.Column("parse_status", sa.String(length=32), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("owner_id", "file_sha256", name="uq_receipts_owner_hash"),
    )
    op.create_index("ix_receipts_owner_id", "receipts", ["owner_id"])
    op.create_table(
        "receipt_line_items",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("receipt_id", sa.String(length=36), sa.ForeignKey("receipts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("line_index", sa.Integer(), nullable=False),
        sa.Column("raw_label", sa.Text(), nullable=False),
        sa.Column("normalized_name", sa.String(length=255), nullable=True),
        sa.Column("brand", sa.String(length=255), nullable=True),
        sa.Column("is_clever", sa.Boolean(), nullable=False),
        sa.Column("is_immer_clever_price", sa.Boolean(), nullable=False),
        sa.Column("is_promo_or_sticker", sa.Boolean(), nullable=False),
        sa.Column("is_discount_excluded", sa.Boolean(), nullable=False),
        sa.Column("is_deposit", sa.Boolean(), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 4), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 4), nullable=True),
        sa.Column("line_total", sa.Numeric(12, 2), nullable=False),
        sa.Column("discount_applied", sa.Numeric(12, 2), nullable=False),
        sa.Column("category", sa.String(length=128), nullable=True),
        sa.Column("tax_code", sa.String(length=1), nullable=True),
    )
    op.create_index("ix_receipt_line_items_receipt_id", "receipt_line_items", ["receipt_id"])
    op.create_table(
        "optimization_reports",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_id", sa.String(length=255), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("total_spend", sa.Numeric(12, 2), nullable=False),
        sa.Column("eligible_spend_20pct", sa.Numeric(12, 2), nullable=False),
        sa.Column("actual_20pct_savings", sa.Numeric(12, 2), nullable=False),
        sa.Column("estimated_missed_savings", sa.Numeric(12, 2), nullable=False),
        sa.Column("clever_vs_brand_recommendations", sa.JSON(), nullable=False),
        sa.Column("oes_progress", sa.JSON(), nullable=False),
        sa.Column("notes", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_optimization_reports_owner_id", "optimization_reports", ["owner_id"])


def downgrade() -> None:
    op.drop_index("ix_optimization_reports_owner_id", table_name="optimization_reports")
    op.drop_table("optimization_reports")
    op.drop_index("ix_receipt_line_items_receipt_id", table_name="receipt_line_items")
    op.drop_table("receipt_line_items")
    op.drop_index("ix_receipts_owner_id", table_name="receipts")
    op.drop_table("receipts")
