import assert from 'node:assert/strict'
import test from 'node:test'

import { ingredientLabel, mealTitle } from '../mealPresentation.ts'

test('keeps a descriptive dish name', () => {
  assert.equal(
    mealTitle({
      name: 'Овсянка с яблоком',
      meal_type: 'breakfast',
      ingredients: [],
    }),
    'Овсянка с яблоком',
  )
})

test('shows ingredients when an old plan contains only the meal type', () => {
  assert.equal(
    mealTitle({
      name: 'Завтрак',
      meal_type: 'breakfast',
      ingredients: [
        { name: 'Овсяные хлопья', amount_g: 70 },
        { name: 'Яблоко', amount_g: 150 },
      ],
    }),
    'Блюдо: Овсяные хлопья, Яблоко',
  )
})

test('shows an ingredient amount in grams', () => {
  assert.equal(
    ingredientLabel({ name: 'Яблоко', amount_g: 150.4 }),
    'Яблоко — 150 г',
  )
})
