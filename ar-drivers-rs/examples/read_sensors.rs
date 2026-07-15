// Modified for JSON output (acc + gyro + magnetometer)
use ar_drivers::{any_glasses, GlassesEvent};

fn main() {
    let mut glasses = any_glasses().unwrap();
    eprintln!("Got glasses, serial={}", glasses.serial().unwrap());

    let mut last_acc: Option<([f32; 3], u64)> = None;
    let mut last_gyro: Option<([f32; 3], u64)> = None;
    let mut last_mag: Option<[f32; 3]> = None;

    loop {
        if let Ok(event) = glasses.read_event() {
            match event {
                GlassesEvent::AccGyro { accelerometer, gyroscope, timestamp } => {
                    last_acc = Some(([accelerometer[0], accelerometer[1], accelerometer[2]], timestamp));
                    last_gyro = Some(([gyroscope[0], gyroscope[1], gyroscope[2]], timestamp));

                    if let (Some((acc, ts)), Some((gyro, _))) = (last_acc, last_gyro) {
                        let mag_str = match last_mag {
                            Some(m) => format!(",[{},{},{}]", m[0], m[1], m[2]),
                            None => String::new(),
                        };
                        println!(
                            "{{\"acc\":[{},{},{}],\"gyro\":[{},{},{}],\"ts\":{}{}}}",
                            acc[0], acc[1], acc[2],
                            gyro[0], gyro[1], gyro[2],
                            ts,
                            mag_str,
                        );
                    }
                }
                GlassesEvent::Magnetometer { magnetometer, .. } => {
                    last_mag = Some([magnetometer[0], magnetometer[1], magnetometer[2]]);
                }
                _ => {}
            }
        }
    }
}
