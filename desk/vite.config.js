import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'
import path from 'path'
import { defineConfig } from 'vite'

export default defineConfig({
  define: {
    __VUE_PROD_HYDRATION_MISMATCH_DETAILS__: 'false',
  },
  plugins: [
    frappeui({
      frontendRoute: '/sapl_hr',
      frappeProxy: true,
      lucideIcons: true,
      jinjaBootData: true,
      buildConfig: {
        outDir: '../sapl/public/desk',
        baseUrl: '/assets/sapl/desk/',
        indexHtmlPath: '../sapl/www/sapl_hr/index.html',
        emptyOutDir: true,
      },
    }),
    vue(),
  ],
  server: {
    port: 8080,
    allowedHosts: true,
    fs: {
      allow: ['..', '../..', '../../..'],
    },
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
      'tailwind.config.js': path.resolve(__dirname, 'tailwind.config.js'),
    },
  },
  optimizeDeps: {
    include: [
      'frappe-ui > feather-icons',
      'showdown',
      'tailwind.config.js',
      'engine.io-client',
      'highlight.js/lib/core',
    ],
  },
})
