"""Pruebas reproducibles de cartera con un apartamento ficticio."""
import unittest
from copy import deepcopy
from cartera import Cartera, Cargo, Pago, Acuerdo, Cuota, reporte


class Prueba(unittest.TestCase):
    def setUp(self):
        self.c = Cartera(':memory:')
        self.addCleanup(self.c.db.close)
        self.c.registrar('T2-304','Administración',300000,'2026-11-01','2026-11-15')
        self.c.aplicar(1,'2026-11-20',pago=100000)

    def test_acuerdo_y_corte(self):
        self.c.aplicar(1,'2026-12-01',cuotas=2,primero='2026-12-05')
        self.c.aplicar(4,'2026-12-06',pago=60000)
        filas = reporte(self.c.eventos(),'2026-12-10')
        self.assertEqual(sum(f[3] for f in filas),140000)
        self.assertEqual(sum(f[3] for f in filas if f[4]<'2026-12-10'),40000)
        self.assertEqual(sum(f[3] for f in filas if f[4]>='2026-12-10'),100000)
        self.assertEqual(reporte(self.c.eventos(),'2026-11-10')[0][3],300000)

    def test_exceso(self):
        antes = self.c.eventos()
        with self.assertRaises(ValueError):
            self.c.aplicar(1,'2026-12-01',pago=200001)
        self.assertEqual(antes,self.c.eventos())

    def test_pago_exacto(self):
        self.c.aplicar(1,'2026-12-01',pago=200000)
        self.assertEqual(reporte(self.c.eventos(),'2026-12-01')[0][3],0)

    def test_fecha_invalida(self):
        with self.assertRaises(ValueError):
            self.c.registrar('T1-101','Mantenimiento',50000,'2026-02-30','2026-03-01')

    def test_texto_del_comprobante(self):
        pago = Pago(2, 'T2-304', 'Administración', 100000, '', 1)
        self.assertEqual(str(pago), 'Pago N.º 2 · T2-304 · Administración · $ 100.000')

    def test_igualdad_de_movimientos(self):
        datos = (2, 'T2-304', 'Administración', 100000, '', 1)
        pago = Pago(*datos)
        self.assertEqual(pago, Pago(*datos))
        self.assertNotEqual(pago, Acuerdo(*datos))
        self.assertNotEqual(pago, Pago(2, 'T2-304', 'Administración', 90000, '', 1))
        self.assertNotEqual(pago, datos)

    def test_diez_movimientos_polimorficos(self):
        # Saldo de todas las obligaciones después de cada llamada a aplicar_a.
        ejemplos = [
            (Cargo(1, 'T2-304', 'Administración', 300000, '2026-11-15', None), 300000),
            (Pago(2, 'T2-304', 'Administración', 100000, '', 1), 200000),
            (Acuerdo(3, 'T2-304', 'Administración', 200000, '', 1), 0),
            (Cuota(4, 'T2-304', 'Cuota 1/2', 100000, '2026-12-05', 1), 100000),
            (Cuota(5, 'T2-304', 'Cuota 2/2', 100000, '2027-01-04', 1), 200000),
            (Pago(6, 'T2-304', 'Cuota 1/2', 60000, '', 4), 140000),
            (Cargo(7, 'T1-101', 'Parqueadero', 50000, '2026-12-15', None), 190000),
            (Pago(8, 'T1-101', 'Parqueadero', 50000, '', 7), 140000),
            (Pago(9, 'T2-304', 'Cuota 1/2', 40000, '', 4), 100000),
            (Pago(10, 'T2-304', 'Cuota 2/2', 100000, '', 5), 0),
        ]
        cuentas = {}
        for movimiento, esperado in ejemplos:
            with self.subTest(numero=movimiento.numero):
                movimiento.aplicar_a(cuentas)
                self.assertEqual(sum(f[3] for f in cuentas.values()), esperado)
        self.assertEqual(list(cuentas), [1, 4, 5, 7])

    def test_reporte_puro_y_ordenado(self):
        self.c.aplicar(1, '2026-11-20', cuotas=2, primero='2026-12-05')
        eventos = [list(e) for e in reversed(self.c.eventos())]
        antes = deepcopy(eventos)
        primero = reporte(eventos, '2026-11-20')
        segundo = reporte(eventos, '2026-11-20')
        self.assertEqual(primero, segundo)
        self.assertEqual([f[3] for f in primero], [0, 100000, 100000])
        primero[1][3] = 7
        self.assertEqual(segundo[1][3], 100000)
        self.assertEqual(eventos, antes)

    def test_tres_cuotas_y_cortes_del_acuerdo(self):
        recibo = self.c.aplicar(1, '2026-11-21', pago=99999)
        self.c.aplicar(1, '2026-12-01', cuotas=3, primero='2026-12-05')
        eventos = self.c.eventos()
        self.assertEqual([f[3] for f in reporte(eventos, '2026-11-30')], [100001])
        filas = reporte(eventos, '2026-12-02')
        self.assertEqual([f[3] for f in filas], [0, 33334, 33334, 33333])
        self.assertEqual(sum(f[3] for f in filas), 100001)
        self.assertEqual([f[4] for f in filas[1:]], ['2026-12-05', '2027-01-04', '2027-02-03'])
        self.assertEqual([(e[0], e[4]) for e in eventos if e[2] == 'Pago'],
                         [(2, 100000), (recibo, 99999)])

    def test_pesos_enteros(self):
        antes = self.c.eventos()
        with self.assertRaises(ValueError):
            self.c.aplicar(1, '2026-11-21', pago=25.5)
        with self.assertRaises(ValueError):
            self.c.registrar('T1-101', 'Garaje', 50.5, '2026-11-01', '2026-11-15')
        self.assertEqual(self.c.eventos(), antes)

