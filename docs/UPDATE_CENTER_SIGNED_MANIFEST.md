# Update Center — manifiesto firmado

El Update Center solo acepta releases cuyo manifiesto tenga una firma Ed25519 válida contra una clave pública que el usuario haya agregado explícitamente a su lista local de confianza.

## Esquema

```json
{
  "version": "5.0.1",
  "download_url": "https://releases.example.org/PICHUSTRAP_5.0.1.zip",
  "sha256": "<64 caracteres hexadecimales>",
  "notes": "Correcciones y mejoras.",
  "release_url": "https://releases.example.org/tag/v5.0.1",
  "signature": {
    "algorithm": "Ed25519",
    "key_id": "pichustrap-release-2026",
    "value": "<firma Base64 de 64 bytes>"
  }
}
```

## Bytes firmados

La firma cubre el objeto JSON completo, excluyendo únicamente el miembro `signature`. Se serializa como UTF-8 con claves ordenadas, separadores `,` y `:` sin espacios, `ensure_ascii=False` y `allow_nan=False`. La firma se calcula sobre esos bytes exactos. El campo `signature` no puede contener campos adicionales.

## Publicación segura

1. Generar una clave Ed25519 fuera del repositorio y proteger la clave privada en un sistema de publicación seguro.
2. Publicar la clave pública raw de 32 bytes codificada en Base64 y su huella SHA-256 por un canal independiente del manifiesto/descarga.
3. Firmar el manifiesto canónico y agregar el bloque `signature`.
4. Publicar el ZIP, calcular SHA-256 sobre los bytes finales y colocar ese hash en el manifiesto antes de firmarlo.
5. No subir nunca la clave privada al repositorio, al ZIP, al manifiesto ni a la app.

El usuario registra el `key_id` y la clave pública Base64 en Update Center. La app muestra la huella SHA-256 para que se contraste independientemente antes de confiar en ella. Cambiar el manifiesto o la descarga sin la clave privada provoca un rechazo (la descarga también comprueba el hash del ZIP).

**Estado de este repositorio:** no se distribuye una clave pública oficial predeterminada ni se declara una identidad de publicador hasta que el proyecto publique una clave/huella verificable por un canal independiente.
