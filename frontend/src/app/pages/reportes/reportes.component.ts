import { Component, NgZone } from '@angular/core';
import { ReporteResultado, ReporteService } from '../../services/reporte.service';

@Component({
  selector: 'app-reportes',
  templateUrl: './reportes.component.html',
  styleUrls: ['./reportes.component.css']
})
export class ReportesComponent {
  consulta = '';
  resultado: ReporteResultado | null = null;
  cargando = false;
  error: string | null = null;

  escuchando = false;
  vozError: string | null = null;
  private recognition: any = null;

  ejemplos = [
    'Muéstrame los trámites atendidos entre el 1 y 15 de junio por el departamento técnico',
    'Trámites urgentes en proceso',
    'Trámites del departamento legal de este mes',
    'Trámites con riesgo de demora alto',
    'Trámites completados con prioridad alta'
  ];

  constructor(private reporteService: ReporteService, private zone: NgZone) {}

  usarEjemplo(e: string): void {
    this.consulta = e;
    this.generar();
  }

  generar(): void {
    const texto = (this.consulta || '').trim();
    if (!texto) { return; }
    this.cargando = true;
    this.error = null;
    this.reporteService.consultar(texto).subscribe({
      next: (res) => {
        this.resultado = res;
        this.cargando = false;
      },
      error: (err) => {
        this.error = err?.error?.detail || 'No se pudo generar el reporte';
        this.cargando = false;
      }
    });
  }

  // ===== Dictado por voz =====
  dictar(): void {
    if (this.escuchando) { return; }
    const w = window as any;
    const SR = w.webkitSpeechRecognition || w.SpeechRecognition;
    if (!SR) {
      this.vozError = 'Tu navegador no soporta dictado por voz. Usa Chrome o Edge.';
      return;
    }
    this.vozError = null;
    const rec = new SR();
    rec.lang = 'es-ES';
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    this.recognition = rec;
    rec.onresult = (e: any) => this.zone.run(() => {
      this.consulta = e.results[0][0].transcript || '';
      this.escuchando = false;
      this.generar();
    });
    rec.onerror = (e: any) => this.zone.run(() => {
      this.escuchando = false;
      this.vozError = 'No se pudo reconocer la voz' + (e?.error ? ` (${e.error})` : '') + '.';
    });
    rec.onend = () => this.zone.run(() => (this.escuchando = false));
    this.escuchando = true;
    rec.start();
  }

  detener(): void {
    if (this.recognition) {
      try { this.recognition.stop(); } catch { /* noop */ }
    }
    this.escuchando = false;
  }

  colorRiesgo(nivel?: string | null): string {
    const c: { [k: string]: string } = { alto: '#e74c3c', medio: '#f39c12', bajo: '#27ae60' };
    return nivel ? (c[nivel] || '#95a5a6') : '#cbd5e1';
  }
}
