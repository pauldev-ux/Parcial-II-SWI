import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule, Routes } from '@angular/router';
import { MetricasComponent } from './metricas.component';

const routes: Routes = [
  { path: '', component: MetricasComponent }
];

@NgModule({
  declarations: [MetricasComponent],
  imports: [
    CommonModule,
    RouterModule.forChild(routes)
  ]
})
export class MetricasModule {}
