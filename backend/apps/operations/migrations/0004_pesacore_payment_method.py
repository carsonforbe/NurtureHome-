"""Move existing Paystack ledger rows to the PesaCore label.

Paystack is switched off. The rows stay, because the money they record is real; only the
method label changes so the choice list stays valid.
"""
from django.db import migrations


def relabel(apps, schema_editor):
    Payment = apps.get_model("operations", "Payment")
    Payment.objects.filter(method="paystack").update(method="pesacore")


def unrelabel(apps, schema_editor):
    Payment = apps.get_model("operations", "Payment")
    Payment.objects.filter(method="pesacore").update(method="paystack")


class Migration(migrations.Migration):
    dependencies = [("operations", "0003_alter_payment_method")]
    operations = [migrations.RunPython(relabel, unrelabel)]
