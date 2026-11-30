import json
from datetime import datetime, timedelta
from html import escape
from io import BytesIO

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.core_models import Bus, Cooperativa, Frecuencia, Ruta
from app.services.operacion import puntos_ruta


def codigo_qr_boleto(codigo):
    payload = json.dumps({"tipo": "boleto-interprovincial", "codigo": codigo}, separators=(",", ":"))
    archivo = BytesIO()
    qrcode.make(payload).save(archivo, format="PNG")
    archivo.seek(0)
    return archivo


def generar_boleto_pdf(db, reserva, boleto):
    frecuencia = db.get(Frecuencia, reserva.frecuencia_id)
    bus = db.get(Bus, reserva.bus_asignado_id or frecuencia.bus_id)
    cooperativa = db.get(Cooperativa, bus.cooperativa_id)
    puntos = puntos_ruta(db, db.get(Ruta, frecuencia.ruta_id))
    origen, destino = puntos[reserva.origen_orden], puntos[reserva.destino_orden]
    inicio = datetime.combine(reserva.fecha_viaje, frecuencia.hora_salida)
    salida = inicio + timedelta(minutes=origen[1])
    llegada = inicio + timedelta(minutes=destino[1])
    tipo_asiento = "VIP" if str(reserva.asiento) in (bus.asientos_vip or "").split(",") else "Normal"

    verde = colors.HexColor("#18564B")
    texto = colors.HexColor("#19322E")
    tenue = colors.HexColor("#4A625A")
    fondo = colors.HexColor("#EEF5F1")
    estilos = {
        "etiqueta": ParagraphStyle("etiqueta", fontSize=9, leading=12, textColor=tenue),
        "valor": ParagraphStyle("valor", fontSize=11, leading=14, textColor=texto),
        "destacado": ParagraphStyle("destacado", fontName="Helvetica-Bold", fontSize=15, leading=18, textColor=texto),
        "titulo": ParagraphStyle("titulo", fontName="Helvetica-Bold", fontSize=25, leading=29, textColor=verde),
        "nota": ParagraphStyle("nota", fontSize=9, leading=13, textColor=tenue),
    }

    def linea(valor, estilo):
        return Paragraph(escape(str(valor)), estilos[estilo])

    def campo(etiqueta, valor, estilo="valor"):
        return [linea(etiqueta, "etiqueta"), linea(valor, estilo)]

    archivo = BytesIO()
    documento = SimpleDocTemplate(archivo, pagesize=A5, leftMargin=24, rightMargin=24,
                                  topMargin=24, bottomMargin=24, title=f"Boleto {reserva.id}",
                                  author="Viajes Ecuador", lang="es-EC", invariant=True)
    ancho = documento.width - 12  # Márgenes interiores del marco de ReportLab.
    mitad = ancho / 2
    ruta = Table([[campo("Origen", origen[0], "destacado"), campo("Destino", destino[0], "destacado")]],
                 colWidths=[mitad, mitad], style=TableStyle([
                     ("BACKGROUND", (0, 0), (-1, -1), fondo), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                     ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                     ("TOPPADDING", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                 ]))
    detalles = Table([
        [campo("Pasajero", reserva.pasajero_nombre or "No registrado"),
         campo("Documento", reserva.pasajero_cedula or "No registrado")],
        [campo("Salida", salida.strftime("%d/%m/%Y · %H:%M")),
         campo("Llegada estimada", llegada.strftime("%d/%m/%Y · %H:%M"))],
        [campo("Asiento", f"{reserva.asiento} · {tipo_asiento}"),
         campo("Bus", f"{bus.numero_disco} · {bus.placa}")],
    ], colWidths=[mitad, mitad], style=TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    acceso = Table([[
        [*campo("Total pagado", f"USD {reserva.precio:.2f}", "destacado"), Spacer(1, 8),
         linea(f"Tarifa: {reserva.tipo_pasajero.replace('_', ' ').lower()}", "nota"),
         linea("Presenta tu cédula y el código QR al abordar.", "nota")],
        Image(codigo_qr_boleto(boleto.codigo), width=104, height=104),
    ]], colWidths=[ancho - 116, 116], style=TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEABOVE", (0, 0), (-1, 0), 0.7, verde),
    ]))
    documento.build([
        linea(cooperativa.nombre, "destacado"), linea("Transporte interprovincial · Ecuador", "etiqueta"),
        Spacer(1, 12), linea("Boleto de viaje", "titulo"), linea(f"Confirmado · #{reserva.id:06d}", "etiqueta"),
        Spacer(1, 13), ruta, Spacer(1, 10), detalles, Spacer(1, 8), acceso, Spacer(1, 11),
        linea("Conserva este boleto en tu dispositivo o imprímelo. La llegada es estimada. "
              "Este boleto acredita el viaje y no sustituye un comprobante tributario.", "nota"),
    ])
    return archivo.getvalue()
