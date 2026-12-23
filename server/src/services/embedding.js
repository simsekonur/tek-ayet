import { pipeline } from '@xenova/transformers'

let model = null

async function getModel() {
  if (!model) {
    model = await pipeline('feature-extraction', 'Xenova/all-MiniLM-L6-v2')
  }
  return model
}

export async function embedText(text) {
  const model = await getModel()
  const output = await model(text, { pooling: 'mean', normalize: true })
  return Array.from(output.data)
}
