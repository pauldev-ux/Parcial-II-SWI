import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import { Tramite } from '../models';

export interface BorradorTramite {
  accion: string;
  solicitante_id: string | null;
  ruta_departamentos: string[];
  prioridad: string;
  asunto: string | null;
  faltantes: string[];
  requiere_confirmacion: boolean;
}

@Injectable({
  providedIn: 'root'
})
export class ChatbotService {
  private apiUrl = `${environment.apiUrl}/chatbot`;

  constructor(private http: HttpClient) {}

  interpretarMensaje(mensaje: string): Observable<BorradorTramite> {
    return this.http.post<BorradorTramite>(`${this.apiUrl}/interpretar`, { mensaje });
  }

  confirmarTramite(borrador: BorradorTramite): Observable<Tramite> {
    return this.http.post<Tramite>(`${this.apiUrl}/confirmar`, borrador);
  }

  /** Sugiere la política de negocio que mejor encaja con una descripción (voz/texto). */
  asignarPolitica(mensaje: string): Observable<AsignacionPolitica> {
    return this.http.post<AsignacionPolitica>(`${this.apiUrl}/asignar-politica`, { mensaje });
  }
}

export interface PoliticaSugerida {
  politica_id: string;
  nombre: string;
  score: number;
  explicacion: string;
  fuente: 'ia' | 'local';
  ruta_departamentos: string[];
}

export interface AsignacionPolitica {
  texto: string;
  fuente: 'ia' | 'local';
  sugerida: PoliticaSugerida | null;
  ranking: PoliticaSugerida[];
  politicas: { id: string; nombre: string }[];
  mensaje?: string;
}