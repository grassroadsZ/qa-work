import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import ui from '@nuxt/ui/vite'

export default defineConfig({
  plugins: [
    vue(),
    ui({
      icon: { clientBundle: { scan: true } },
      ui: {
        colors: { primary: 'brand', neutral: 'stone' },
        button: { defaultVariants: { size: 'sm' } },
        input: { defaultVariants: { size: 'sm' } },
        select: { defaultVariants: { size: 'sm' } },
        textarea: { defaultVariants: { size: 'sm' } },
        badge: { defaultVariants: { size: 'sm', variant: 'subtle' } },
        table: { slots: { th: 'bg-[#f2f6f4] text-[#42554e]', tr: 'hover:bg-[#eef5f2]/70 transition-colors' } },
        card: { slots: { root: 'rounded-2xl shadow-[0_1px_3px_rgba(10,42,37,0.06)]' } },
      },
    }),
  ],
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:8000' } },
})
