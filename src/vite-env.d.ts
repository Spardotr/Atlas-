/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 'api' conecta la interfaz con el backend; sin definir, usa los datos simulados del prototipo. */
  readonly VITE_DATA_SOURCE?: 'api' | 'mock'
}
