import { Component, OnInit } from '@angular/core';
import { MetricasService } from '../../services/metricas.service';
import { AlertaMetrica, CuelloBotella, ResumenMetricas, TiempoActividad } from '../../models';

@Component({
  selector: 'app-metricas',
  templateUrl: './metricas.component.html',
  styleUrls: ['./metricas.component.css']
})
export class MetricasComponent implements OnInit {
  cargando = false;
  error: string | null = null;

  alertas: AlertaMetrica[] = [];
  cuellos: CuelloBotella[] = [];
  tiempos: TiempoActividad[] = [];
  principalCuello: CuelloBotella | null = null;

  constructor(private metricasService: MetricasService) {}

  ngOnInit(): void {
    this.cargar();
  }

  cargar(): void {
    this.cargando = true;
    this.error = null;
    this.metricasService.obtenerResumen().subscribe({
      next: (r: ResumenMetricas) => {
        this.alertas = r.alertas || [];
        this.cuellos = r.cuellos_botella || [];
        this.tiempos = r.tiempos_actividad || [];
        this.principalCuello = r.principal_cuello || null;
        this.cargando = false;
      },
      error: () => {
        this.error = 'No se pudieron cargar las métricas';
        this.cargando = false;
      }
    });
  }

  /** Ancho relativo de la barra de cuello de botella (0-100%) */
  anchoBarra(c: CuelloBotella): number {
    const max = Math.max(...this.cuellos.map((x) => x.indice_cuello), 1);
    return Math.round((c.indice_cuello / max) * 100);
  }

  formatoTiempo(minutos: number): string {
    if (minutos === null || minutos === undefined) {
      return '—';
    }
    if (minutos < 60) {
      return `${minutos} min`;
    }
    const horas = minutos / 60;
    if (horas < 24) {
      return `${horas.toFixed(1)} h`;
    }
    return `${(horas / 24).toFixed(1)} días`;
  }

  claseNivel(nivel: string): string {
    return 'alerta-' + (nivel || 'media');
  }

  trackByCuello(_: number, c: CuelloBotella): string {
    return c.departamento;
  }

  trackByTiempo(_: number, t: TiempoActividad): string {
    return t.departamento;
  }
}
