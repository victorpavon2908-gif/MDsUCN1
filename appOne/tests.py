from datetime import date, timedelta
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from appOne.views.utils import tendencia_prestamos_ultimas_12_semanas


class TendenciaPrestamosTests(SimpleTestCase):
    def test_returns_twelve_weeks_and_fills_weeks_without_loans(self):
        hoy = date(2026, 12, 21)
        primer_dia = hoy - timedelta(days=83)
        prestamos = Mock()
        prestamos.filter.return_value.values_list.return_value = [
            primer_dia,
            hoy,
            hoy,
        ]

        with patch('django.utils.timezone.localdate', return_value=hoy):
            dias, totales = tendencia_prestamos_ultimas_12_semanas(prestamos)

        self.assertEqual(len(dias), 12)
        self.assertEqual(dias[0], '29/9')
        self.assertEqual(dias[-1], '15/12')
        self.assertEqual(totales, [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2])
