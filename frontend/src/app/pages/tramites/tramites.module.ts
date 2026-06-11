import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { ReactiveFormsModule, FormsModule } from '@angular/forms';
import { TramitesComponent } from './tramites.component';
import { SharedModule } from '../../components/shared.module';

@NgModule({
  declarations: [TramitesComponent],
  imports: [
    CommonModule,
    ReactiveFormsModule,
    FormsModule,
    SharedModule,
    RouterModule.forChild([
      { path: '', component: TramitesComponent }
    ])
  ]
})
export class TramitesModule {}
