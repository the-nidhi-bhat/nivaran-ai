import CitizenNav from '@/components/citizen/CitizenNav';
import styles from './citizen-layout.module.css';

export default function CitizenLayout({children}:{children:React.ReactNode}){
  return <div className={styles.shell}>
    <CitizenNav/>
    <div className={styles.content}>{children}</div>
  </div>;
}
