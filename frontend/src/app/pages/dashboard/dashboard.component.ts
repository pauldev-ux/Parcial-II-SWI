import { Component, OnInit } from '@angular/core';
import { UsuarioService } from '../../services/usuario.service';
import { DashboardService, EstadisticasDashboard } from '../../services/dashboard.service';
import { MlService, ResumenML } from '../../services/ml.service';
import { Usuario } from '../../models';

@Component({
  selector: 'app-dashboard',
  templateUrl: './dashboard.component.html',
  styleUrls: ['./dashboard.component.css']
})
export class DashboardComponent implements OnInit {
  usuarioActual: Usuario | null = null;
  estadisticas: EstadisticasDashboard | null = null;
  cargando = true;
  error: string | null = null;

  // Monitoreo inteligente (ML) — independiente del dashboard clásico
  ml: ResumenML | null = null;
  mlCargando = false;
  mlError: string | null = null;

  constructor(
    private usuarioService: UsuarioService,
    private dashboardService: DashboardService,
    private mlService: MlService
  ) {}

  ngOnInit(): void {
    this.usuarioService.obtenerUsuarioActual().subscribe(usuario => {
      this.usuarioActual = usuario;
    });

    this.cargarEstadisticas();
    this.cargarML();
  }

  actualizar(): void {
    this.cargarEstadisticas();
    this.cargarML();
  }

  cargarML(): void {
    this.mlCargando = true;
    this.mlError = null;
    this.mlService.obtenerResumen().subscribe({
      next: (data) => {
        this.ml = data;
        this.mlCargando = false;
      },
      error: () => {
        // El módulo ML no debe romper el dashboard clásico.
        this.mlError = 'No se pudo cargar el monitoreo inteligente';
        this.mlCargando = false;
      }
    });
  }

  colorNivel(nivel: string): string {
    const c: { [k: string]: string } = { alto: '#e74c3c', medio: '#f39c12', bajo: '#27ae60' };
    return c[nivel] || '#95a5a6';
  }

  colorSeveridad(sev: string): string {
    const c: { [k: string]: string } = { alta: '#e74c3c', media: '#f39c12', baja: '#3498db' };
    return c[sev] || '#95a5a6';
  }

  cargarEstadisticas(): void {
    this.cargando = true;
    this.error = null;
    this.dashboardService.obtenerEstadisticas().subscribe({
      next: (data) => {
        this.estadisticas = data;
        this.cargando = false;
      },
      error: (err) => {
        this.error = 'Error al cargar estadísticas';
        this.cargando = false;
        console.error('Error:', err);
      }
    });
  }

  obtenerColorEstado(estado: string): string {
    const colores: { [key: string]: string } = {
      'solicitado': '#3498db',
      'en_proceso': '#f39c12',
      'aceptado': '#27ae60',
      'completado': '#27ae60',
      'rechazado': '#e74c3c'
    };
    return colores[estado] || '#95a5a6';
  }

  obtenerColorPrioridad(prioridad: string): string {
    const colores: { [key: string]: string } = {
      'baja': '#bdc3c7',
      'normal': '#3498db',
      'alta': '#f39c12',
      'urgente': '#e74c3c'
    };
    return colores[prioridad] || '#95a5a6';
  }

  logout(): void {
    this.usuarioService.logout();
  }
}

