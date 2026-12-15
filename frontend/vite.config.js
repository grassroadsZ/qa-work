import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import ui from '@nuxt/ui/vite'

export default defineConfig({
  plugins: [
    vue(),
    ui({
      icon: { clientBundle: { scan: true } },
      ui: {
        colors: { primary: 'brand', neutral: 'neutral' },
        button: { defaultVariants: { size: 'sm' }, slots: { base: 'rounded-[10px]' } },
        input: { defaultVariants: { size: 'sm' }, slots: { base: 'rounded-[10px]' } },
        select: { defaultVariants: { size: 'sm' }, slots: { base: 'rounded-[10px]' } },
        textarea: { defaultVariants: { size: 'sm' }, slots: { base: 'rounded-[10px]' } },
        badge: { defaultVariants: { size: 'sm', variant: 'subtle' }, slots: { base: 'rounded-full font-normal' } },
        table: { slots: { th: 'bg-[#f5f5f7] text-[#6e6e73] font-normal', tr: 'hover:bg-[#f5f5f7]' } },
        card: { slots: { root: 'rounded-2xl bg-white ring-1 ring-[#e8e8ed] shadow-none divide-[#ececf0]' } },
      },
    }),
  ],
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:8000' } },
})
