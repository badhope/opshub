/* OpsHub custom pass — based on three.js r160 OutputPass (MIT), modified to composite
   an isolated bloom texture over the scene while preserving canvas transparency. */
import {
	ColorManagement, RawShaderMaterial, UniformsUtils, LinearToneMapping,
	ReinhardToneMapping, CineonToneMapping, AgXToneMapping, ACESFilmicToneMapping, SRGBTransfer
} from '../three.module.min.js';
import { Pass, FullScreenQuad } from './Pass.js';

const AlphaBloomShader = {
	name: 'AlphaBloomShader',
	uniforms: {
		tDiffuse: { value: null },
		tBloom: { value: null },
		toneMappingExposure: { value: 1 },
		bloomOpacity: { value: 0.65 },
	},
	vertexShader: /* glsl */`
		precision highp float;
		uniform mat4 modelViewMatrix;
		uniform mat4 projectionMatrix;
		attribute vec3 position;
		attribute vec2 uv;
		varying vec2 vUv;
		void main() {
			vUv = uv;
			gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
		}`,
	fragmentShader: /* glsl */`
		precision highp float;
		uniform sampler2D tDiffuse;
		uniform sampler2D tBloom;
		uniform float bloomOpacity;
		varying vec2 vUv;
		#include <tonemapping_pars_fragment>
		#include <colorspace_pars_fragment>
		void main() {
			vec4 scene = texture2D( tDiffuse, vUv );
			vec3 bloom = texture2D( tBloom, vUv ).rgb;
			vec3 col = scene.rgb + bloom;
			#ifdef LINEAR_TONE_MAPPING
				col = LinearToneMapping( col );
			#elif defined( REINHARD_TONE_MAPPING )
				col = ReinhardToneMapping( col );
			#elif defined( CINEON_TONE_MAPPING )
				col = OptimizedCineonToneMapping( col );
			#elif defined( ACES_FILMIC_TONE_MAPPING )
				col = ACESFilmicToneMapping( col );
			#elif defined( AGX_TONE_MAPPING )
				col = AgXToneMapping( col );
			#endif
			#ifdef SRGB_TRANSFER
				col = sRGBTransferOETF( vec4( col, 1.0 ) ).rgb;
			#endif
			col = clamp( col, 0.0, 1.0 );
			float colA = clamp( max( max( col.r, col.g ), col.b ), 0.0, 1.0 );
			float glowA = colA * bloomOpacity;
			// opaque scene pixels keep full colour; transparent background gets a soft, premultiplied glow overlay
			vec3 outRgb = mix( col * bloomOpacity, col, scene.a );
			float outA = clamp( mix( glowA, 1.0, scene.a ), 0.0, 1.0 );
			gl_FragColor = vec4( min( outRgb, vec3( outA ) ), outA );
		}`,
};

class AlphaBloomOutputPass extends Pass {
	constructor(bloomPass) {
		super();
		this.bloomPass = bloomPass;
		this.uniforms = UniformsUtils.clone(AlphaBloomShader.uniforms);
		this.material = new RawShaderMaterial({
			name: AlphaBloomShader.name,
			uniforms: this.uniforms,
			vertexShader: AlphaBloomShader.vertexShader,
			fragmentShader: AlphaBloomShader.fragmentShader,
		});
		this.fsQuad = new FullScreenQuad(this.material);
		this._outputColorSpace = null;
		this._toneMapping = null;
	}
	render(renderer, writeBuffer, readBuffer) {
		this.uniforms.tDiffuse.value = readBuffer.texture;
		this.uniforms.tBloom.value = this.bloomPass.bloomTexture();
		this.uniforms.toneMappingExposure.value = renderer.toneMappingExposure;
		if (this._outputColorSpace !== renderer.outputColorSpace || this._toneMapping !== renderer.toneMapping) {
			this._outputColorSpace = renderer.outputColorSpace;
			this._toneMapping = renderer.toneMapping;
			this.material.defines = {};
			if (ColorManagement.getTransfer(this._outputColorSpace) === SRGBTransfer) this.material.defines.SRGB_TRANSFER = '';
			if (this._toneMapping === LinearToneMapping) this.material.defines.LINEAR_TONE_MAPPING = '';
			else if (this._toneMapping === ReinhardToneMapping) this.material.defines.REINHARD_TONE_MAPPING = '';
			else if (this._toneMapping === CineonToneMapping) this.material.defines.CINEON_TONE_MAPPING = '';
			else if (this._toneMapping === ACESFilmicToneMapping) this.material.defines.ACES_FILMIC_TONE_MAPPING = '';
			else if (this._toneMapping === AgXToneMapping) this.material.defines.AGX_TONE_MAPPING = '';
			this.material.needsUpdate = true;
		}
		renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer);
		this.fsQuad.render(renderer);
	}
	dispose() {
		this.material.dispose();
		this.fsQuad.dispose();
	}
}

export { AlphaBloomOutputPass };
