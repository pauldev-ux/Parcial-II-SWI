import { NgModule } from '@angular/core';
import { RouterModule, Routes } from '@angular/router';
import { AuthGuard } from './core/guards/auth.guard';

const routes: Routes = [
  { path: '', redirectTo: '/dashboard', pathMatch: 'full' },

  {
    path: 'login',
    loadChildren: () => import('./pages/login/login.module').then(m => m.LoginModule)
  },

  {
    path: 'dashboard',
    loadChildren: () => import('./pages/dashboard/dashboard.module').then(m => m.DashboardModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin', 'funcionario'] }
  },

  {
    path: 'monitor',
    loadChildren: () => import('./pages/monitor/monitor.module').then(m => m.MonitorModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin', 'funcionario'] }
  },

  {
    path: 'analytics',
    loadChildren: () => import('./pages/analytics/analytics.module').then(m => m.AnalyticsModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin', 'funcionario', 'cliente'] }
  },

  {
    path: 'metricas',
    loadChildren: () => import('./pages/metricas/metricas.module').then(m => m.MetricasModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin', 'funcionario'] }
  },

  {
    path: 'tramites',
    loadChildren: () => import('./pages/tramites/tramites.module').then(m => m.TramitesModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin', 'funcionario'] }
  },

  {
    path: 'ejecucion',
    loadChildren: () => import('./pages/ejecucion/ejecucion.module').then(m => m.EjecucionModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin', 'funcionario'] }
  },

  {
    path: 'politicas',
    loadChildren: () => import('./pages/politicas/politicas.module').then(m => m.PoliticasModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin', 'funcionario'] }
  },

  {
    path: 'formularios',
    loadChildren: () => import('./pages/formularios/formularios.module').then(m => m.FormulariosModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin'] }
  },

  {
    path: 'reportes',
    loadChildren: () => import('./pages/reportes/reportes.module').then(m => m.ReportesModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin'] }
  },

  {
    path: 'departamentos',
    loadChildren: () => import('./pages/departamentos/departamentos.module').then(m => m.DepartamentosModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin'] }
  },

  {
    path: 'usuarios',
    loadChildren: () => import('./pages/usuarios/usuarios.module').then(m => m.UsuariosModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin'] }
  },

  {
    path: 'chatbot',
    loadChildren: () => import('./pages/chatbot/chatbot.module').then(m => m.ChatbotModule),
    canActivate: [AuthGuard],
    data: { roles: ['admin'] }
  }
];

@NgModule({
  imports: [RouterModule.forRoot(routes)],
  exports: [RouterModule]
})
export class AppRoutingModule {}