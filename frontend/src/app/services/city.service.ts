import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import { City } from '../models/city.model';

@Injectable({ providedIn: 'root' })
export class CityService {
  private readonly base = `${environment.apiUrl}/cities`;

  constructor(private http: HttpClient) {}

  getCities(): Observable<City[]> {
    return this.http.get<City[]>(`${this.base}/`);
  }

  addCity(name: string): Observable<City> {
    return this.http.post<City>(`${this.base}/`, { name });
  }

  refreshWeather(cityId: number): Observable<{ detail: string }> {
    return this.http.post<{ detail: string }>(`${this.base}/${cityId}/refresh`, {});
  }

  deleteCity(cityId: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/${cityId}`);
  }
}
