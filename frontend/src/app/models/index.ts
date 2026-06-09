// Modelos de Usuario
export interface Usuario {
  id?: string;
  username: string;
  nombre: string;
  rol: 'admin' | 'cliente' | 'funcionario';
  departamento?: string;
  activo: boolean;
  fecha_creacion?: Date;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  usuario: Usuario;
}

// Modelos de Departamento
export interface Departamento {
  id?: string;
  nombre: string;
  codigo?: string;
  activo: boolean;
  fecha_creacion?: Date;
  fecha_actualizacion?: Date;
}

// Modelos de Política de Negocio
export type TipoNodo = 'inicio' | 'fin' | 'actividad' | 'decision';

export interface Nodo {
  id: string;
  nombre: string;
  departamento: string;
  descripcion: string;
  tipo_nodo: TipoNodo;
  tipo_flujo: 'lineal' | 'alternativo' | 'iterativo' | 'paralelo';
  requiere_formulario: boolean;
  formulario_id?: string | null;
  x: number;
  y: number;
  orden: number;
}

export interface Conexion {
  id: string;
  nodo_origen: string;
  nodo_destino: string;
  tipo: string;
  condicion?: string;
}

// Modelos de Formulario dinámico
export type TipoComponente = 'label' | 'textarea' | 'button' | 'grid';

export interface ComponenteFormulario {
  id: string;
  tipo: TipoComponente;
  etiqueta?: string;
  nombre_campo?: string;
  placeholder?: string;
  requerido?: boolean;
  orden: number;
  propiedades?: { [key: string]: any };
}

export interface Formulario {
  id?: string;
  nombre: string;
  descripcion?: string;
  componentes: ComponenteFormulario[];
  creado_por?: string;
  fecha_creacion?: Date;
  fecha_actualizacion?: Date;
}

export interface PoliticaNegocio {
  id?: string;
  nombre: string;
  descripcion: string;
  nodos: Nodo[];
  conexiones: Conexion[];
  departamentos: string[];
  estado: 'borrador' | 'activa' | 'inactiva' | 'eliminada';
  creado_por: string;
  colaboradores: string[];
  fecha_creacion?: Date;
  fecha_actualizacion?: Date;
}

// Modelos de Métricas / Cuellos de botella
export interface TiempoActividad {
  departamento: string;
  tiempo_promedio_minutos: number;
  tiempo_maximo_minutos: number;
  pasos_completados: number;
}

export interface CuelloBotella {
  departamento: string;
  tramites_activos: number;
  espera_promedio_minutos: number;
  espera_maxima_minutos: number;
  tiempo_proceso_promedio_minutos: number;
  indice_cuello: number;
}

export interface AlertaMetrica {
  tipo: 'retraso' | 'sobrecarga';
  nivel: 'alta' | 'media' | 'baja';
  departamento?: string;
  referencia?: string;
  prioridad?: string;
  minutos?: number;
  umbral_minutos?: number;
  tramites_activos?: number;
  umbral?: number;
  mensaje: string;
}

export interface ResumenMetricas {
  tiempos_actividad: TiempoActividad[];
  cuellos_botella: CuelloBotella[];
  alertas: AlertaMetrica[];
  total_alertas: number;
  principal_cuello: CuelloBotella | null;
}

// Modelos de Asistencia de IA durante el llenado
export interface SugerenciaIA {
  campo?: string;
  valor_sugerido?: string;
  motivo?: string;
}

export interface ValidacionIA {
  campo?: string | null;
  nivel: 'error' | 'advertencia' | 'ok';
  mensaje: string;
}

export interface AsistenciaIA {
  sugerencias: SugerenciaIA[];
  validaciones: ValidacionIA[];
  recomendaciones: string[];
  fuente: 'ia' | 'local';
}

// Modelos de Trámite
export interface Tramite {
  id?: string;
  referencia: string;
  cliente: string;
  asunto: string;
  departamento?: string;
  ruta_departamentos?: string[];
  estado: 'solicitado' | 'en_proceso' | 'aceptado' | 'completado' | 'rechazado' | 'observado';
  prioridad: 'baja' | 'normal' | 'alta' | 'urgente';
  usuario_asignado?: string;
  fecha_creacion?: Date;
  fecha_actualizacion?: Date;
}
