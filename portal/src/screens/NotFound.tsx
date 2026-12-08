import { Link } from 'react-router-dom';
import { TitleBand } from '../components/TitleBand';

export default function NotFound() {
  return (
    <>
      <TitleBand
        docTitle="Not found"
        title="Page not found"
        sub="This page does not exist, or it is outside what your role can see."
      />
      <div className="page-body">
        <Link className="tm-btn btn-primary self-start" to="/">
          Go to Home
        </Link>
      </div>
    </>
  );
}
