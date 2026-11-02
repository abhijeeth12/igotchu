import { useEffect, useState } from 'react';
import axios from 'axios';
import { Comment } from './components/Comment';

const stripeKey = import.meta.env.VITE_STRIPE_SECRET_KEY;

export function App() {
  const [comments, setComments] = useState<any[]>([]);
  useEffect(() => {
    axios.post('/api/login', { user: 'demo' }).then((r) => {
      localStorage.setItem('authToken', r.data.token);
    });
    axios.get('/api/comments').then((r) => setComments(r.data));
  }, []);
  return (
    <main>
      <img src="/logo.png" />
      <div onClick={() => setComments([])}>Clear</div>
      {comments.map((c) => <Comment key={c.id} html={c.body} />)}
    </main>
  );
}
