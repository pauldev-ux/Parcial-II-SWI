import { Component, OnDestroy, OnInit } from '@angular/core';
import { Subscription, forkJoin, of, timer } from 'rxjs';
import { catchError, switchMap } from 'rxjs/operators';
import { UsuarioService } from '../../services/usuario.service';
import { DashboardService, EstadisticasDashboard } from '../../services/dashboard.service';
import { MetricasService } from '../../services/metricas.service';
import { ResumenMetricas, Usuario } from '../../models';

interface MonitorStats {
  label: string;
  value: number;
  icon: string;
  color: string;
  trend: string;
}

interface SaludFlujo {
  label: string;
  valor: number; // 0-100
}

interface ActividadReciente {
  id: string;
  tipo: string;
  descripcion: string;
  usuario: string;
  tiempo: string;
}

/** Intervalo de auto-actualización del monitor (ms). */
const REFRESCO_MS = 5000;

@Component({
  selector: 'app-monitor',
  templateUrl: './monitor.component.html',
  styleUrls: ['./monitor.component.css']
})
export class MonitorComponent implements OnInit, OnDestroy {
  usuarioActual: Usuario | null = null;

  stats: MonitorStats[] = [];
  saludFlujo: SaludFlujo[] = [];
  recentActivities: ActividadReciente[] = [];

  enLinea = false;
  ultimaActualizacion: Date | null = null;

  private sub?: Subscription;

  constructor(
    private usuarioService: UsuarioService,
    private dashboardService: DashboardService,
    private metricasService: MetricasService
  ) {}

  ngOnInit(): void {
    this.usuarioService.obtenerUsuarioActual().subscribe((usuario) => {
      this.usuarioActual = usuario;
    });

    // Polling: se actualiza solo cada REFRESCO_MS sin recargar la página (sin F5).
    this.sub = timer(0, REFRESCO_MS)
      .pipe(
        switchMap(() =>
          forkJoin({
            dashboard: this.dashboardService.obtenerEstadisticas(),
            metricas: this.metricasService.obtenerResumen()
          }).pipe(
            // Si una petición falla, devolvemos null para NO cortar el polling:
            // el timer debe seguir reintentando en el próximo ciclo.
            catchError(() => of(null))
          )
        )
      )
      .subscribe((datos) => {
        if (!datos) {
          this.enLinea = false; // mantiene los últimos datos visibles
          return;
        }
        this.actualizar(datos.dashboard, datos.metricas);
        this.enLinea = true;
        this.ultimaActualizacion = new Date();
      });
  }

  ngOnDestroy(): void {
    this.sub?.unsubscribe();
  }

  private actualizar(dash: EstadisticasDashboard, metricas: ResumenMetricas): void {
    const porEstado = dash.tramitesPorEstado || {};
    const total = dash.estadoGeneral?.totalTramites || 0;

    const finales = ['completado', 'rechazado'];
    const activos = Object.keys(porEstado)
      .filter((e) => !finales.includes(e))
      .reduce((acc, e) => acc + (porEstado[e] || 0), 0);

    const completados = porEstado['completado'] || 0;
    const enCola = porEstado['solicitado'] || 0;
    const totalAlertas = metricas.total_alertas || 0;

    this.stats = [
      { label: 'Trámites Activos', value: activos, icon: '⏳', color: '#f39c12', trend: `${total} en total` },
      { label: 'Completados', value: completados, icon: '✅', color: '#27ae60', trend: `${dash.estadoGeneral?.tramitesEsteMes || 0} este mes` },
      { label: 'En Cola', value: enCola, icon: '📋', color: '#3498db', trend: 'solicitados sin atender' },
      {
        label: 'Alertas',
        value: totalAlertas,
        icon: totalAlertas > 0 ? '🚨' : '🟢',
        color: totalAlertas > 0 ? '#e74c3c' : '#27ae60',
        trend: totalAlertas > 0 ? 'requieren atención' : 'sin alertas'
      }
    ];

    const pct = (n: number) => (total > 0 ? Math.round((n / total) * 100) : 0);
    const enProceso = (porEstado['en_proceso'] || 0) + (porEstado['aceptado'] || 0);
    // "Salud" del flujo: penaliza la cantidad de alertas (más alertas, menos salud).
    const salud = Math.max(0, 100 - totalAlertas * 15);

    this.saludFlujo = [
      { label: 'Completados', valor: pct(completados) },
      { label: 'En proceso', valor: pct(enProceso) },
      { label: 'En cola', valor: pct(enCola) },
      { label: 'Salud (sin alertas)', valor: salud }
    ];

    this.recentActivities = (dash.ultimosTramites || []).map((t) => ({
      id: t.id,
      tipo: t.estado || 'desconocido',
      descripcion: `${t.referencia} — ${t.cliente}`,
      usuario: t.prioridad || 'normal',
      tiempo: this.tiempoRelativo(t.fechaCreacion)
    }));
  }

  /** Convierte una fecha ISO en texto relativo ("hace 5 min"). */
  tiempoRelativo(iso?: string): string {
    if (!iso) {
      return '';
    }
    const fecha = new Date(iso).getTime();
    if (isNaN(fecha)) {
      return '';
    }
    const segundos = Math.max(0, Math.floor((Date.now() - fecha) / 1000));
    if (segundos < 60) { return 'hace instantes'; }
    const minutos = Math.floor(segundos / 60);
    if (minutos < 60) { return `hace ${minutos} min`; }
    const horas = Math.floor(minutos / 60);
    if (horas < 24) { return `hace ${horas} h`; }
    const dias = Math.floor(horas / 24);
    return `hace ${dias} d`;
  }

  getHealthColor(value: number): string {
    if (value >= 80) return '#27ae60';
    if (value >= 60) return '#f39c12';
    return '#e74c3c';
  }

  getActivityTypeClass(tipo: string): string {
    return 'activity-badge-' + (tipo || '').toLowerCase();
  }
}
