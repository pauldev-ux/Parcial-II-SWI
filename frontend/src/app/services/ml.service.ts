import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';

export interface RiesgoTramite {
  tramite_id: string;
  referencia: string;
  cliente?: string;
  departamento?: string;
  responsable?: string;
  prioridad?: string;
  estado?: string;
  nivel: 'bajo' | 'medio' | 'alto';
  score: number;
  espera_nodo_min: number;
  factores: string[];
}

export interface RecomendacionTramite extends RiesgoTramite {
  urgencia: number;
  motivo: string;
  posicion?: number;
}

export interface AnomaliaML {
  tipo: 'tiempo' | 'acumulacion' | 'responsable' | string;
  severidad: 'alta' | 'media' | 'baja' | string;
  referencia?: string;
  departamento?: string;
  responsable?: string;
  mensaje: string;
}

export interface ResumenML {
  modelo: string;
  generado: string;
  total_activos: number;
  conteo_riesgo: { alto: number; medio: number; bajo: number };
  riesgos: RiesgoTramite[];
  recomendaciones: RecomendacionTramite[];
  anomalias: AnomaliaML[];
  total_anomalias: number;
}

/**
 * Cliente del módulo de monitoreo inteligente (ML) del backend.
 * Si en el futuro el ML se extrae a un microservicio aparte, sólo cambia
 * `apiUrl` por la URL de ese servicio.
 */
@Injectable({
  providedIn: 'root'
})
export class MlService {
  private apiUrl = `${environment.apiUrl}/ml`;

  constructor(private http: HttpClient) {}

  obtenerResumen(): Observable<ResumenML> {
    return this.http.get<ResumenML>(`${this.apiUrl}/resumen`);
  }

  obtenerRiesgos(): Observable<RiesgoTramite[]> {
    return this.http.get<RiesgoTramite[]>(`${this.apiUrl}/riesgo-demora`);
  }

  obtenerRecomendaciones(): Observable<RecomendacionTramite[]> {
    return this.http.get<RecomendacionTramite[]>(`${this.apiUrl}/recomendaciones`);
  }

  obtenerAnomalias(): Observable<AnomaliaML[]> {
    return this.http.get<AnomaliaML[]>(`${this.apiUrl}/anomalias`);
  }
}
