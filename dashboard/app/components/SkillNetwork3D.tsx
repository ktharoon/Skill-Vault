'use client'

import { useEffect, useRef } from 'react'

export default function SkillNetwork3D() {
  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    import('three').then((THREE) => {
      const scene = new THREE.Scene()
      scene.background = new THREE.Color(0x050507)

      const camera = new THREE.PerspectiveCamera(
        60,
        container.clientWidth / container.clientHeight,
        0.1,
        1000
      )
      camera.position.set(0, 60, 120)

      const renderer = new THREE.WebGLRenderer({ antialias: true })
      renderer.setSize(container.clientWidth, container.clientHeight)
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
      container.appendChild(renderer.domElement)

      const controls = new THREE.OrbitControls(camera, renderer.domElement)
      controls.enableDamping = true

      const ambient = new THREE.AmbientLight(0x404040, 0.6)
      scene.add(ambient)

      const light = new THREE.PointLight(0x00d4ff, 1, 300)
      light.position.set(40, 40, 40)
      scene.add(light)

      const geometry = new THREE.SphereGeometry(2, 16, 16)
      const colors = [0x00d4ff, 0xa855f7, 0x10b981, 0xf59e0b]
      const nodes: THREE.Mesh[] = []

      for (let i = 0; i < 12; i++) {
        const material = new THREE.MeshStandardMaterial({
          color: colors[i % colors.length],
          emissive: colors[i % colors.length],
          emissiveIntensity: 0.2,
        })
        const mesh = new THREE.Mesh(geometry, material)
        mesh.position.set(
          (Math.random() - 0.5) * 80,
          (Math.random() - 0.5) * 40,
          (Math.random() - 0.5) * 30
        )
        scene.add(mesh)
        nodes.push(mesh)
      }

      const edgeMaterial = new THREE.LineBasicMaterial({
        color: 0x334155,
        transparent: true,
        opacity: 0.3,
      })
      for (let i = 0; i < nodes.length - 1; i++) {
        const geometry = new THREE.BufferGeometry().setFromPoints([
          nodes[i].position,
          nodes[i + 1].position,
        ])
        const line = new THREE.Line(geometry, edgeMaterial)
        scene.add(line)
      }

      function animate() {
        requestAnimationFrame(animate)
        controls.update()
        renderer.render(scene, camera)
      }
      animate()

      function onResize() {
        camera.aspect = container.clientWidth / container.clientHeight
        camera.updateProjectionMatrix()
        renderer.setSize(container.clientWidth, container.clientHeight)
      }
      window.addEventListener('resize', onResize)

      return () => {
        window.removeEventListener('resize', onResize)
        renderer.dispose()
        scene.traverse((object) => {
          if (object instanceof THREE.Mesh) {
            object.geometry.dispose()
            object.material.dispose()
          }
        })
      }
    })
  }, [])

  return (
    <div
      ref={containerRef}
      className="w-full h-[500px] bg-slate-950 rounded-lg border border-slate-800"
    />
  )
}
