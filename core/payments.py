import sys
import secrets
from pathlib import Path
from dataclasses import dataclass

sys.path.append(str(Path(__file__).resolve().parent.parent))
import config


@dataclass
class PaymentResult:
    success: bool
    reference: str
    provider: str
    message: str
    checkout_url: str = ""


def _sim_ref() -> str:
    return secrets.token_hex(4).upper()


def charge_efectivo(amount: float) -> PaymentResult:
    return PaymentResult(
        success=True,
        reference=f"EFE-{_sim_ref()}",
        provider="EFECTIVO",
        message=f"Pago en efectivo de {config.CURRENCY_SYMBOL}{amount:.2f} al recibir.",
    )


def charge_tarjeta(amount: float) -> PaymentResult:
    return PaymentResult(
        success=True,
        reference=f"TRJ-{_sim_ref()}",
        provider="TARJETA",
        message=f"Cargo de {config.CURRENCY_SYMBOL}{amount:.2f} procesado correctamente.",
    )


def charge_transferencia(amount: float) -> PaymentResult:
    return PaymentResult(
        success=True,
        reference=f"TRF-{_sim_ref()}",
        provider="TRANSFERENCIA",
        message=(
            f"Transferencia de {config.CURRENCY_SYMBOL}{amount:.2f} pendiente de verificacion.\n"
            f"Banco: {config.TRANSFERENCIA_BANCO}\n"
            f"CLABE: {config.TRANSFERENCIA_CLABE}\n"
            f"Titular: {config.TRANSFERENCIA_TITULAR}"
        ),
    )


def charge_mercadopago(amount: float, description: str) -> PaymentResult:
    if config.MERCADOPAGO_TOKEN:
        try:
            import mercadopago
            sdk = mercadopago.SDK(config.MERCADOPAGO_TOKEN)
            pref = sdk.preference().create({
                "items": [{
                    "title": description,
                    "quantity": 1,
                    "unit_price": float(amount),
                    "currency_id": config.CURRENCY,
                }]
            })["response"]
            return PaymentResult(
                success=True,
                reference=pref["id"],
                provider="MERCADOPAGO",
                message="Preferencia creada. Redirige al cliente al checkout.",
                checkout_url=pref.get("init_point", ""),
            )
        except Exception as e:
            return PaymentResult(False, "", "MERCADOPAGO", str(e))
    return PaymentResult(
        success=True,
        reference=f"MP-{_sim_ref()}",
        provider="MERCADOPAGO",
        message=f"MercadoPago simulado aprobado por {config.CURRENCY_SYMBOL}{amount:.2f}.",
    )


def charge(amount: float, description: str = "Pedido SaborExpress") -> PaymentResult:
    return charge_tarjeta(amount)
