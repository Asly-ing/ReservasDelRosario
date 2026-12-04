"""Reservas del Rosario · Asly Acuña y equipo. Cartera a fecha de corte."""
import sqlite3
from abc import ABC, abstractmethod
from dataclasses import astuple, dataclass
from datetime import date, timedelta


def fecha(texto):
    """Valida una fecha ISO y devuelve su representación normalizada."""
    return date.fromisoformat(texto).isoformat()


@dataclass(frozen=True)
class MovimientoCartera(ABC):
    numero: int
    apto: str
    concepto: str
    valor: int
    vence: str
    origen: int | None

    def __str__(self):
        pesos = format(self.valor, ',d').replace(',', '.')
        return f'{type(self).__name__} N.º {self.numero} · {self.apto} · {self.concepto} · $ {pesos}'

    def __eq__(self, otro):
        """Dos movimientos coinciden si tienen la misma clase y los mismos campos."""
        if type(self) is not type(otro):
            return NotImplemented
        return astuple(self) == astuple(otro)

    @abstractmethod
    def aplicar_a(self, cuentas):
        """Aplica el movimiento sobre el estado local del reporte."""


class Cargo(MovimientoCartera):
    def aplicar_a(self, cuentas):
        cuentas[self.numero] = [self.numero, self.apto, self.concepto, self.valor, self.vence]


class Cuota(Cargo):
    """Herencia: cada cuota abre una obligación con su propio ID, igual que un cargo."""


class Pago(MovimientoCartera):
    def aplicar_a(self, cuentas):
        cuentas[self.origen][3] -= self.valor


class Acuerdo(MovimientoCartera):
    def aplicar_a(self, cuentas):
        # El saldo completo pasa a las cuotas de la misma transacción.
        cuentas[self.origen][3] = 0


# Diccionario de despacho: conserva los nombres almacenados en SQLite.
CLASE_POR_TIPO = {'Cargo': Cargo, 'Pago': Pago, 'Acuerdo': Acuerdo, 'Cuota': Cuota}


def reporte(eventos, corte):
    """Reconstruye las obligaciones al cierre del día indicado."""
    cuentas = {}  # Diccionario de obligaciones por ID de cargo o cuota.
    # Procesamiento funcional: sorted crea otra secuencia y cada consulta usa estado nuevo.
    for numero, apto, tipo, concepto, valor, dia, vence, origen in sorted(eventos, key=lambda e: (e[5], e[0])):
        if dia > corte:
            break
        movimiento = CLASE_POR_TIPO[tipo](numero, apto, concepto, valor, vence, origen)
        movimiento.aplicar_a(cuentas)  # Polimorfismo: la clase determina la operación.
    return list(cuentas.values())


class Cartera:
    """Paradigma orientado a objetos: controla las operaciones sobre el historial."""
    def __init__(self, ruta):
        self.db = sqlite3.connect(ruta)
        self.db.execute('CREATE TABLE IF NOT EXISTS eventos(id INTEGER PRIMARY KEY, apto TEXT, tipo TEXT, concepto TEXT, valor INTEGER, dia TEXT, vence TEXT, origen INTEGER)')

    def eventos(self):
        """Recupera el historial en orden de registro."""
        return self.db.execute('SELECT * FROM eventos ORDER BY id').fetchall()

    def registrar(self, apto, concepto, valor, dia, vence):
        """Crea un cargo identificado por torre y apartamento."""
        dia, vence = fecha(dia), fecha(vence)
        if not apto.strip() or not concepto.strip() or type(valor) is not int or valor <= 0 or vence < dia:
            raise ValueError('Revise el apartamento, concepto, valor positivo y vencimiento.')
        with self.db:
            self._anotar(apto.strip().upper(), 'Cargo', concepto.strip(), valor, dia, vence, None)

    def _anotar(self, apto, tipo, concepto, valor, dia, vence, origen):
        return self.db.execute('INSERT INTO eventos VALUES(NULL,?,?,?,?,?,?,?)',
                               (apto, tipo, concepto, valor, dia, vence, origen)).lastrowid

    def aplicar(self, origen, dia, pago=None, cuotas=None, primero=None):
        """Registra un abono o redistribuye el saldo completo en cuotas cada 30 días."""
        dia = fecha(dia)
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            eventos = self.eventos()
            fila = next((f for f in reporte(eventos, dia) if f[0] == origen), None)
            if not fila or fila[3] <= 0 or any(e[7] == origen and e[5] > dia for e in eventos):
                raise ValueError('Seleccione una obligación pendiente y revise la fecha del último movimiento.')
            _, apto, concepto, saldo, _ = fila
            if pago is not None:
                if type(pago) is not int or not 0 < pago <= saldo:
                    raise ValueError('El pago debe ser positivo y estar dentro del saldo.')
                return self._anotar(apto, 'Pago', concepto, pago, dia, '', origen)
            inicio = date.fromisoformat(primero)
            if type(cuotas) is not int or not 2 <= cuotas <= min(24, saldo) or inicio.isoformat() < dia:
                raise ValueError('Use de 2 a 24 cuotas positivas y un primer vencimiento desde la fecha del acuerdo.')
            self._anotar(apto, 'Acuerdo', concepto, saldo, dia, '', origen)
            base, extra = divmod(saldo, cuotas)
            for i in range(cuotas):
                limite = inicio + timedelta(days=30*i)
                self._anotar(apto, 'Cuota', f'{concepto} · {i+1}/{cuotas}', base + (i < extra), dia, limite.isoformat(), origen)

