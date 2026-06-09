import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  AlertaMetrica,
  CuelloBotella,
  ResumenMetricas,
  TiempoActividad
} from '../models';

@Injectable({
  providedIn: 'root'
})
export class MetricasService {
  private apiUrl = 'http://localhost:8000/api/v1/metricas';

  constructor(private http: HttpClient) {}

  obtenerResumen(): Observable<ResumenMetricas> {
    return this.http.get<ResumenMetricas>(`${this.apiUrl}/resumen`);
  }

  obtenerCuellosBotella(): Observable<CuelloBotella[]> {
    return this.http.get<CuelloBotella[]>(`${this.apiUrl}/cuellos-botella`);
  }

  obtenerAlertas(): Observable<AlertaMetrica[]> {
    return this.http.get<AlertaMetrica[]>(`${this.apiUrl}/alertas`);
  }

  obtenerTiemposActividad(): Observable<TiempoActividad[]> {
    return this.http.get<TiempoActividad[]>(`${this.apiUrl}/tiempos-actividad`);
  }
}
