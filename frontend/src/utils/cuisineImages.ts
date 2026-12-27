export const HERO_FEAST_IMAGE = '/images/hero-feast.jpg';
export const EMPTY_ORDER_IMAGE = '/images/empty-order.jpg';

export function getCuisineImage(cuisine: string | undefined): string {
  const key = (cuisine || '').toLowerCase();
  if (key.includes('chinese') || key.includes('asian') || key.includes('noodle') || key.includes('seafood')) {
    return '/images/cuisine-asian.jpg';
  }
  if (key.includes('healthy') || key.includes('salad') || key.includes('bowl')) {
    return '/images/cuisine-healthy.jpg';
  }
  if (key.includes('dessert') || key.includes('sweet')) {
    return '/images/cuisine-dessert.jpg';
  }
  return '/images/cuisine-indian.jpg';
}

export const CUISINE_STORIES = [
  {
    name: 'South Indian',
    subtitle: 'Crisp dosas & spice',
    image: '/images/cuisine-indian.jpg',
  },
  {
    name: 'North Indian',
    subtitle: 'Slow-simmered gravies',
    image: '/images/cuisine-indian.jpg',
  },
  {
    name: 'Biryani',
    subtitle: 'Saffron & layered rice',
    image: '/images/hero-feast.jpg',
  },
  {
    name: 'Chinese',
    subtitle: 'Wok-tossed aromatics',
    image: '/images/cuisine-asian.jpg',
  },
  {
    name: 'Healthy',
    subtitle: 'Fresh bowls & balance',
    image: '/images/cuisine-healthy.jpg',
  },
  {
    name: 'Desserts',
    subtitle: 'Warm sweets & saffron',
    image: '/images/cuisine-dessert.jpg',
  },
  {
    name: 'Street Food',
    subtitle: 'Bold chaat & crunch',
    image: '/images/cuisine-indian.jpg',
  },
  {
    name: 'Seafood',
    subtitle: 'Coastal spices & heat',
    image: '/images/cuisine-asian.jpg',
  },
] as const;
